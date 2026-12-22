"""Rank active Pinterest topics and choose daily production volume from performance."""
from __future__ import annotations

from datetime import datetime, timezone
import re


def normalize_market_family(topic: str, niche: str = "") -> str:
    """Return a stable product-family key for automatic production rotation.

    Audience and use-case modifiers (for example, men's socks and socks for
    plantar fasciitis) intentionally collapse to the same product family.
    Unknown markets return an empty key and are excluded from automatic production until classified.
    """
    value = re.sub(r"[^a-z0-9]+", " ", f"{topic or ''} {niche or ''}".casefold()).strip()
    rules = (
        # Specific product families must precede broad gift terminology.
        # Pinterest shopping categories with strong current outbound-click momentum.
        ("wallets & card cases", ("wallet", "wallets", "card case", "card cases", "card holder", "card holders")),
        ("eyewear", ("glasses", "sunglasses", "eyewear")),
        ("food storage", ("food storage", "food container", "food containers", "storage container", "storage containers")),
        ("home fragrance", ("home fragrance", "home fragrances", "candles", "candle", "scented candles", "wax melts")),
        ("keychains", ("keychain", "keychains", "key ring", "key rings")),
        ("hair tools", ("hair tool", "hair tools", "curling iron", "hair dryer", "straightener", "styling brush")),
        ("bags & luggage", ("luggage", "suitcase", "suitcases", "duffel bag", "duffel bags", "tote bag", "tote bags")),
        ("headwear", ("headwear", "hat", "hats", "beanie", "beanies", "cap", "caps")),
        ("jewelry & charms", ("jewelry", "jewellery", "charm", "charms", "pendant", "pendants", "watch", "watches")),
        ("drinkware", ("coffee cup", "coffee cups", "tea cup", "tea cups", "mug", "mugs", "drinkware")),
        ("cycling accessories", ("cycling accessory", "cycling accessories", "bike accessory", "bike accessories")),
        ("kids toys", ("kids toy", "kids toys", "children toy", "children toys")),
        ("books & learning", ("book for learning", "books for learning", "stock market book", "stock market books")),
        ("winter gloves", ("winter glove", "winter gloves")),
        ("water filters", ("water filter", "water filters")),
        ("stickers", ("sticker", "stickers")),
        ("hair-brush cleaning", ("hair brush", "hair brushes", "hairbrush", "hairbrushes", "comb cleaning", "cleaning hair brushes")),
        ("workwear jackets", ("workwear jacket", "workwear jackets")),
        ("travel accessories", ("travel accessory", "travel accessories")),
        ("solar lights", ("solar light", "solar lights")),
        ("cookware", ("cookware", "glass top stove", "glass-top stove")),
        ("bathroom organizers", ("bathroom organizer", "bathroom organizers", "under sink organizer", "under-sink organizer")),
        ("wall decor", ("wall decoration", "wall decorations", "wall decor")),
        ("garden tools", ("garden tool", "garden tools")),
        ("gift ideas", ("gift", "gifts", "gift idea", "gift ideas", "gift guide", "gift guides")),
        ("compost bins", ("compost bin", "compost bins")),
        ("garden seeds", ("garden seed", "garden seeds")),
        ("car accessories", ("car accessory", "car accessories", "auto accessories")),
        ("party favors", ("party favor", "party favors")),
        ("socks", ("sock", "socks")),
        ("shoes", ("shoe", "shoes", "sneaker", "sneakers", "boot", "boots", "footwear", "sandals", "slippers")),
        ("dog beds", ("dog bed", "dog beds", "pet bed", "pet beds")),
        ("cat trees", ("cat tree", "cat trees")),
        ("lunch bags", ("lunch bag", "lunch bags")),
        ("backpacks", ("backpack", "backpacks", "rucksack")),
        ("handbags", ("handbag", "handbags", "purse", "purses", "crossbody")),
        ("headphones", ("headphone", "headphones", "earbud", "earbuds")),
        ("phone accessories", ("phone case", "phone cases", "phone accessory", "phone accessories", "phone charger")),
        ("pet travel carriers", ("pet travel carrier", "pet travel carriers", "pet carrier", "pet carriers", "cat carrier", "dog carrier")),
        ("pet toys", ("pet toy", "pet toys", "dog toy", "dog toys", "cat toy", "cat toys")),
    )
    for family, phrases in rules:
        if any(re.search(r"\b" + re.escape(phrase) + r"\b", value) for phrase in phrases):
            return family
    return ""


def _is_eligible_market_phrase(topic: str) -> bool:
    """Keep product-market opportunities; reject local, geographic, source, and stale promo queries."""
    value = re.sub(r"\\s+", " ", str(topic or "")).strip().casefold()
    if not value:
        return False
    blocked = (
        r"\\bnear me\\b", r"\\bnearby\\b", r"\\bwhere to buy\\b",
        r"\\b(?:shop|shops|store|stores)\\s+near\\b",
        r"\\b(?:uk|united kingdom|australia|canada|usa|united states)\\b",
        r"\\b(?:wirecutter|reviews?|review|reddit)\\b",
        r"\\b(?:black friday|cyber monday|clearance)\\b",
    )
    return not any(re.search(pattern, value) for pattern in blocked)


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
                         analytics: list[dict], max_topics: int = 500,
                         family_pin_limit: int | None = None,
                         family_opportunities: list[dict] | None = None) -> list[dict]:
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
    reference_time = datetime.now(timezone.utc)
    for opportunity in opportunities:
        if str(opportunity.get("status") or "discovered") not in {"discovered", "approved"}:
            continue
        topic_id = str(opportunity.get("id") or "")
        topic_name = str(opportunity.get("opportunity_title") or "")
        if not topic_id or not _is_eligible_market_phrase(topic_name):
            continue
        last_seen = opportunity.get("last_seen_at")
        age_days = None
        if last_seen:
            try:
                parsed = datetime.fromisoformat(str(last_seen).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                age_days = max(0.0, (reference_time - parsed.astimezone(timezone.utc)).total_seconds() / 86400)
            except (TypeError, ValueError):
                age_days = None
        # A market with no observed signal for 60 days is no longer auto-produced.
        # It remains in the research inventory and can return when seen again.
        if age_days is not None and age_days > 60:
            continue
        explanation = opportunity.get("score_explanation") or {}
        trend_direction = str(explanation.get("trend_direction") or "insufficient history")
        trend_points = int(explanation.get("trend_series_points") or 0)
        acceleration = str(explanation.get("trend_acceleration") or "insufficient history")
        if trend_direction == "declining" and trend_points >= 3:
            market_stage = "fading"
        elif trend_direction == "rising" and acceleration == "accelerating":
            market_stage = "accelerating"
        elif trend_direction == "rising":
            market_stage = "rising"
        elif age_days is not None and age_days > 30:
            market_stage = "cooling"
        elif trend_direction == "stable":
            market_stage = "steady"
        else:
            market_stage = "new watch"
        stats = performance.get(topic_id, {
            "impressions": 0.0, "saves": 0.0, "outbound_clicks": 0.0, "pin_clicks": 0.0,
        })
        impressions, saves, clicks = stats["impressions"], stats["saves"], stats["outbound_clicks"]
        # Weak engagement is a reason to test a different creative angle, not
        # proof that the whole market has no value. Keep one low-cost test slot.
        low_engagement = impressions >= 1500 and saves == 0 and clicks == 0
        base = float(opportunity.get("score") or 0)
        bonus = min(25.0, clicks * 5.0) + min(15.0, saves * 1.5) + min(8.0, impressions / 500.0)
        # Give Pinterest shopping-category click momentum a bounded, explicit
        # preference so generic autocomplete scores do not crowd out platform signals.
        pinterest_click_mom = explanation.get("pinterest_category_outbound_click_mom_pct")
        pinterest_evidence_count = int(explanation.get("pinterest_outbound_click_evidence_count") or 0)
        try:
            pinterest_click_mom = float(pinterest_click_mom) if pinterest_click_mom is not None else None
        except (TypeError, ValueError):
            pinterest_click_mom = None
        pinterest_adjustment = 0.0
        if pinterest_evidence_count > 0 and pinterest_click_mom is not None:
            pinterest_adjustment = (
                min(30.0, 22.0 + max(0.0, pinterest_click_mom) * 0.25)
                if pinterest_click_mom > 0 else
                max(-10.0, pinterest_click_mom * 0.25)
            )
        lifecycle_adjustment = -12.0 if market_stage == "fading" else -4.0 if market_stage == "cooling" else 3.0 if market_stage == "accelerating" else 0.0
        engagement_adjustment = -8.0 if low_engagement else 0.0
        target = 0 if market_stage == "fading" else 1 if low_engagement else 5 if clicks >= 3 or saves >= 12 else 3 if clicks >= 1 or saves >= 4 else 1
        ranked.append({
            "id": topic_id, "topic": topic_name,
            "niche": str(opportunity.get("niche") or ""),
            "status": str(opportunity.get("status") or "discovered"),
            "base_score": base, "combined_score": base + bonus + pinterest_adjustment + lifecycle_adjustment + engagement_adjustment,
            "pinterest_category_outbound_click_mom_pct": pinterest_click_mom,
            "pinterest_market_adjustment": round(pinterest_adjustment, 2),
            "daily_target": target, "performance": stats,
            "engagement_status": "low_engagement_retest" if low_engagement else "normal",
            "market_stage": market_stage, "trend_direction": trend_direction,
            "trend_acceleration": acceleration, "last_seen_age_days": round(age_days, 1) if age_days is not None else None,
        })
    ranked.sort(key=lambda item: (item["combined_score"], item["base_score"], item["topic"]), reverse=True)

    # Automatic production treats audience/use-case variants as one product
    # family. It works on a family until its lifetime Pin budget is reached,
    # then rotates to the next market family instead of producing near-duplicates.
    if family_pin_limit is not None:
        limit = max(1, int(family_pin_limit))
        # Count Pins against the complete opportunity history, not only active
        # opportunities. Otherwise closing an old opportunity would erase its
        # contribution to the lifetime product-family cap.
        family_source = family_opportunities if family_opportunities is not None else opportunities
        opportunity_families = {
            str(row.get("id") or ""): normalize_market_family(
                str(row.get("opportunity_title") or ""), str(row.get("niche") or "")
            ) for row in family_source
        }
        family_counts: dict[str, int] = {}
        for pin in pins:
            family = opportunity_families.get(str(pin.get("opportunity_id") or ""), "")
            if family:
                family_counts[family] = family_counts.get(family, 0) + 1
        selected: list[dict] = []
        selected_families: set[str] = set()
        for item in ranked:
            family = normalize_market_family(item["topic"], item.get("niche") or "")
            if not family:
                # Fail closed: unknown families must never bypass the lifetime cap.
                continue
            if family_counts.get(family, 0) >= limit or family in selected_families:
                continue
            selected.append(item)
            selected_families.add(family)
        ranked = selected

    return ranked[:max(1, min(500, int(max_topics)))]
