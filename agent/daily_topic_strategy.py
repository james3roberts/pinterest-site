"""Rank active Pinterest topics and allocate a bounded daily production budget."""
from __future__ import annotations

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
    """Choose up to 20 topics; high-performing topics earn more daily Pins."""
    pin_to_topic = {
        str(pin.get("id")): str(pin.get("opportunity_id"))
        for pin in pins if pin.get("id") and pin.get("opportunity_id")
    }
    performance = {}
    for row in analytics:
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
        target = 5 if clicks >= 3 or saves >= 12 else 4 if clicks >= 1 or saves >= 4 else 3
        ranked.append({
            "id": topic_id, "topic": str(opportunity.get("opportunity_title") or ""),
            "niche": str(opportunity.get("niche") or ""),
            "status": str(opportunity.get("status") or "discovered"),
            "base_score": base, "combined_score": base + bonus,
            "daily_target": target, "performance": stats,
        })
    ranked.sort(key=lambda item: (item["combined_score"], item["base_score"], item["topic"]), reverse=True)
    return ranked[:max(1, min(20, int(max_topics)))]


def allocate_daily_targets(active_topics: list[dict], available_slots: int) -> list[dict]:
    """Allocate slots fairly in rank order, then give spare slots to top performers."""
    remaining = max(0, int(available_slots))
    selected = []
    requested_by_id = {}
    # First give each ranked topic one chance, so the daily budget tests more
    # than one market when capacity permits.
    for topic in active_topics:
        if remaining <= 0:
            break
        requested = max(1, min(5, int(topic.get("daily_target") or 1)))
        selected.append({**topic, "daily_target": 1})
        requested_by_id[str(topic.get("id") or len(selected))] = requested
        remaining -= 1

    # If only a few topics are active, spend unused capacity on the strongest
    # topics rather than leaving the account below its configured budget.
    while remaining > 0:
        progressed = False
        for row in selected:
            key = str(row.get("id") or "")
            if row["daily_target"] < requested_by_id.get(key, 1):
                row["daily_target"] += 1
                remaining -= 1
                progressed = True
                if remaining <= 0:
                    break
        if not progressed:
            break
    return selected


def weekly_informational_capacity(commercial_count: int, informational_count: int,
                                  ratio: int = 10, reserved: int = 0) -> int:
    """Return remaining info-Pin allowance under a rolling commercial ratio."""
    denominator = max(5, min(10, int(ratio)))
    allowance = max(0, int(commercial_count)) // denominator
    used = max(0, int(informational_count)) + max(0, int(reserved))
    return max(0, allowance - used)
