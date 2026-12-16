"""Rank active Pinterest topics and choose daily production volume from performance."""
from __future__ import annotations


_TOPIC_STOP_WORDS = {
    "a", "an", "and", "for", "in", "of", "the", "to", "with",
    "best", "top", "ideas", "idea", "gift", "gifts", "guide",
    "buying", "shopping", "products", "product",
}

def _topic_tokens(value: str) -> set[str]:
    """Return meaningful words for conservative near-duplicate topic detection."""
    import re
    return {
        token for token in re.findall(r"[a-z0-9]+", str(value or "").casefold())
        if len(token) > 1 and token not in _TOPIC_STOP_WORDS
    }


def _is_near_duplicate_topic(candidate: str, selected: list[str]) -> bool:
    """Reject audience/condition variants that share almost the same product topic."""
    candidate_tokens = _topic_tokens(candidate)
    if len(candidate_tokens) < 2:
        return False
    for existing in selected:
        existing_tokens = _topic_tokens(existing)
        if len(existing_tokens) < 2:
            continue
        shared = len(candidate_tokens & existing_tokens)
        smaller = min(len(candidate_tokens), len(existing_tokens))
        # Require at least two meaningful shared words and strong containment.
        # This catches closely related audience/condition variants without
        # merging distinct product types or gift audiences.
        if shared >= 2 and shared / smaller >= 0.65:
            return True
    return False

def _metric_value(node, key: str) -> float:
    if not isinstance(node, dict):
        return 0.0
    summary = node.get("summary_metrics")
    if isinstance(summary, dict) and isinstance(summary.get(key), (int, float)):
        return float(summary[key])
    if isinstance(node.get("all"), dict):
        value = _metric_value(node["all"], key)
        if value:
            return value
    if isinstance(node.get("daily_metrics"), list):
        return sum(_metric_value(row.get("metrics") or {}, key)
                   for row in node["daily_metrics"] if isinstance(row, dict))
    if isinstance(node.get(key), (int, float)):
        return float(node[key])
    for value in node.values():
        if isinstance(value, dict):
            found = _metric_value(value, key)
            if found:
                return found
    return 0.0

def choose_active_topics(opportunities: list[dict], pins: list[dict],
                         analytics: list[dict], max_topics: int = 20) -> list[dict]:
    """Choose topics using each Pin's latest cumulative analytics snapshot.

    Pinterest's Pin analytics endpoint returns a cumulative window (the worker
    currently requests the latest 90 days). Daily syncs therefore create
    overlapping snapshots for the same Pin. Counting every snapshot would
    multiply impressions, saves, and outbound clicks by the number of syncs.
    """
    pin_to_topic = {
        str(pin.get("id")): str(pin.get("opportunity_id"))
        for pin in pins if pin.get("id") and pin.get("opportunity_id")
    }
    latest_by_pin = {}
    for row in analytics:
        pin_id = str(row.get("pin_id") or "")
        if pin_id not in pin_to_topic:
            continue
        period_end = str(row.get("period_end") or "")
        previous = latest_by_pin.get(pin_id)
        if previous is None or period_end > str(previous.get("period_end") or ""):
            latest_by_pin[pin_id] = row

    performance = {}
    for row in latest_by_pin.values():
        topic_id = pin_to_topic.get(str(row.get("pin_id") or ""))
        if not topic_id:
            continue
        metrics = row.get("metrics") or {}
        totals = performance.setdefault(topic_id, {
            "impressions": 0.0, "saves": 0.0, "outbound_clicks": 0.0, "pin_clicks": 0.0,
        })
        totals["impressions"] += _metric_value(metrics, "IMPRESSION")
        totals["saves"] += _metric_value(metrics, "SAVE")
        totals["outbound_clicks"] += _metric_value(metrics, "OUTBOUND_CLICK")
        totals["pin_clicks"] += _metric_value(metrics, "PIN_CLICK")
    ranked = []
    for opportunity in opportunities:
        if str(opportunity.get("status") or "discovered") not in {"discovered", "approved"}:
            continue
        topic_id = str(opportunity.get("id") or "")
        if not topic_id:
            continue
        stats = performance.get(topic_id, {
            "impressions": 0.0, "saves": 0.0, "outbound_clicks": 0.0, "pin_clicks": 0.0,
        })
        impressions, saves, clicks = stats["impressions"], stats["saves"], stats["outbound_clicks"]
        if impressions >= 1500 and saves == 0 and clicks == 0:
            continue
        base = float(opportunity.get("score") or 0)
        bonus = min(25.0, clicks * 5.0) + min(15.0, saves * 1.5) + min(8.0, impressions / 500.0)
        target = 5 if clicks >= 3 or saves >= 12 else 3 if clicks >= 1 or saves >= 4 else 1
        ranked.append({
            "id": topic_id, "topic": str(opportunity.get("opportunity_title") or ""),
            "niche": str(opportunity.get("niche") or ""),
            "status": str(opportunity.get("status") or "discovered"),
            "base_score": base, "combined_score": base + bonus,
            "daily_target": target, "performance": stats,
        })
    ranked.sort(key=lambda item: (item["combined_score"], item["base_score"], item["topic"]), reverse=True)

    # Preserve score order while avoiding a daily queue dominated by tiny
    # audience/condition variations of the same product phrase.
    diverse = []
    selected_topics = []
    for item in ranked:
        if _is_near_duplicate_topic(item["topic"], selected_topics):
            continue
        diverse.append(item)
        selected_topics.append(item["topic"])
        if len(diverse) >= max(1, min(20, int(max_topics))):
            break
    return diverse
