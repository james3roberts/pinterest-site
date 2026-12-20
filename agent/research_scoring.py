"""Commercial-intent scoring for JRC Market Hunter.

Scores are transparent research heuristics, not demand forecasts or sales probabilities.
A trend only becomes an opportunity when it contains both explicit shopping intent
and a recognizable consumer product/category. All signals remain stored as raw research.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re

NICHE_TERMS = {
    "Outdoor & Seasonal Gear": {
        "heated", "thermal", "insulated", "winter", "snow", "camping", "hiking",
        "fishing", "tent", "sleeping", "cooler", "lantern", "backpack", "outdoor",
        "ski", "snowboard", "gloves", "sleepingbag", "waterproof",
    },
    "Beauty & Personal Care": {
        "beauty", "skincare", "skin", "makeup", "cosmetic", "hair", "shampoo",
        "serum", "fragrance", "perfume", "nail", "mascara", "lipstick", "moisturizer",
        "sunscreen", "hairdryer", "curling", "straightener", "deodorant", "toothpaste",
        "toothbrush", "razor", "razors", "shaver", "shavers", "floss", "mouthwash",
        "soap", "bodywash", "hygiene", "toiletry", "toiletries", "comb", "hairbrush",
        "nailclipper", "nailclippers", "cottonswabs", "cottonpads", "wipes",
    },
    "Fashion & Accessories": {
        "fashion", "clothing", "dress", "coat", "jacket", "boots", "shoes",
        "sneakers", "jersey", "jerseys", "handbag", "purse", "jewelry", "sunglasses", "jeans", "leggings",
        "backpack", "wallet", "belt", "socks", "keychain", "keychains",
    },
    "Home & Decor": {
        "home", "decor", "furniture", "bedding", "mattress", "curtain", "lamp",
        "rug", "pillow", "sofa", "couch", "blanket", "blankets", "comforter", "towel", "towels", "bathmat", "bathmats", "curtains", "wall",
    },
    "Kitchen & Appliances": {
        "kitchen", "coffee", "mixer", "blender", "fryer", "cookware", "pan",
        "knife", "espresso", "airfryer", "keurig", "toaster", "cooktop",
        "pressurecooker", "airfryer",
    },
    "Pets": {
        "pet", "dog", "puppy", "cat", "kitten", "aquarium", "leash", "crate",
        "litter", "puppies", "kittens", "dogbed", "catbed", "dogfood", "catfood",
    },
    "Tools & Workwear": {
        "drill", "saw", "workwear", "workboot", "hardhat",
        "vest", "safety", "heater", "measuring", "screwdriver", "impactdriver",
        "toolbox", "ladder",
    },
    "Tech & Gaming": {
        "headphones", "headset", "headsets", "earbuds", "phone", "laptop", "tablet", "monitor",
        "keyboard", "mouse", "gaming", "console", "camera", "charger", "smartwatch",
        "speaker", "projector", "router",
    },
    "Fitness & Outdoors": {
        "fitness", "workout", "gym", "bike", "bicycle", "treadmill", "yoga",
        "luggage", "travel", "running", "weights", "dumbbells", "rowing", "walking",
    },
    "Organization & Cleaning": {
        "organizer", "organizers", "storage", "cleaning", "mop", "shelf", "shelving", "container", "cable", "microfiber", "brush", "brushes", "shower",
        "label", "laundry", "vacuum", "declutter",
    },
    "Baby & Kids": {
        "baby", "babies", "stroller", "carseat", "diaper", "crib", "highchair",
        "toddler", "child", "children", "kids", "toy", "toys", "monitor",
    },
    "Garden & Outdoor Living": {
        "garden", "gardening", "lawn", "grill", "bbq", "firepit", "planter",
        "greenhouse", "patio", "mower", "trimmer", "sprinkler", "seed", "seeds", "pot", "pots", "compost", "solar", "lights",
    },
    "Toys & Gifts": {
        "gift", "gifts", "toy", "toys", "boardgame", "puzzle", "party",
        "lego", "doll", "stocking", "present",
    },
    "Office & School": {
        "office", "desk", "chair", "stationery", "notebook", "printer", "paper",
        "pen", "pencil", "school", "supplies", "calculator", "filing", "organizer", "label", "labels",
    },
    "Automotive & Mobility": {
        "car", "auto", "automotive", "vehicle", "tire", "tyre", "dashcam", "mount", "mounts",
        "seatcover", "floor", "mat", "rack", "jump", "starter", "motorcycle",
        "scooter", "ebike", "bicycle", "charger", "battery",
    },
    "Books & Learning": {
        "book", "books", "textbook", "workbook", "learning", "educational",
        "flashcards", "reading", "study", "course",
    },
    "Music & Instruments": {
        "guitar", "piano", "drum", "microphone", "amplifier", "instrument",
        "music", "ukulele", "violin", "keyboard", "speaker", "audio",
    },
    "Arts, Crafts & Hobbies": {
        "craft", "hobby", "sewing", "crochet", "knitting", "paint", "canvas",
        "beads", "resin", "scrapbook", "embroidery", "sticker", "stickers", " Cricut".strip().lower(),
    },
    "Sports & Recreation": {
        "sports", "fitness", "exercise", "workout", "gym", "ball", "soccer",
        "basketball", "football", "baseball", "tennis", "golf", "pickleball",
        "fishing", "hunting", "camping", "hiking", "cycling", "kayak",
    },
    "Household & Cleaning": {
        "cleaning", "vacuum", "mop", "detergent", "broom", "washer", "dryer",
        "laundry", "steamer", "iron", "trash", "bin", "bins", "airpurifier",
        "sponge", "sponges", "trashbag", "trashbags", "papertowel", "papertowels",
        "dishsoap", "dishwasher", "toiletpaper", "tissue", "tissues", "foil", "wrap",
    },
    "Food & Drink Accessories": {
        "coffee", "espresso", "tea", "water", "bottle", "tumbler", "food",
        "storage", "lunchbox", "cooler", "thermos", "filter", "filters", "baking", "utensil", "utensils", "ice", "tray", "trays", "container", "containers", "bottle", "bottles", "towel", "towels",
    },
}

# Product nouns are deliberately narrower than category hints. "Winter", "home",
# "skin", or "gaming" alone do not prove a specific purchasable product.
PRODUCT_TERMS = {
    "boots", "shoes", "sneakers", "jersey", "jerseys", "bed", "beds", "handbag", "purse", "jacket", "jackets", "coat", "coats", "jeans",
    "leggings", "socks", "wallet", "belt", "sunglasses", "dress", "gloves",
    "tent", "sleeping", "cooler", "lantern", "backpack", "snowboard", "skis",
    "shampoo", "serum", "perfume", "mascara", "lipstick", "moisturizer",
    "sunscreen", "hairdryer", "curling", "straightener", "mattress", "curtain",
    "lamp", "rug", "pillow", "sofa", "couch", "blanket", "comforter",
    "mixer", "blender", "fryer", "cookware", "pan", "knife", "vacuum",
    "espresso", "toaster", "keurig", "dogbed", "catbed", "dogfood", "catfood",
    "leash", "crate", "litter", "drill", "saw", "hardhat", "vest", "screwdriver",
    "toolbox", "ladder", "headphones", "headset", "headsets", "earbuds", "phone", "laptop", "tablet",
    "monitor", "keyboard", "mouse", "console", "camera", "charger", "smartwatch",
    "speaker", "projector", "router", "treadmill", "dumbbells", "weights",
    "organizer", "mop", "shelf", "container", "grill", "mower", "trimmer",
    "sprinkler", "toy", "toys", "ball", "balls", "puzzle", "lego", "doll", "boardgame",
    "stroller", "carseat", "diaper", "crib", "highchair", "monitor", "notebook", "tools",
    "printer", "paper", "pen", "pencil", "calculator", "desk", "chair",
    "dashcam", "seatcover", "tire", "tyre", "floor", "rack", "starter",
    "motorcycle", "scooter", "ebike", "book", "books", "textbook", "workbook",
    "flashcards", "guitar", "piano", "drum", "microphone", "amplifier",
    "ukulele", "violin", "sewing", "crochet", "knitting", "canvas", "beads",
    "resin", "scrapbook", "embroidery", "ball", "pickleball", "kayak",
    "broom", "washer", "dryer", "steamer", "iron", "airpurifier", "thermos",
    "bottle", "bottles", "tumbler", "lunchbox", "food",
    "sticker", "stickers", "keychain", "keychains", "grip", "grips", "cable",
    "cables", "cableorganizer", "organizers", "tool", "label", "labels", "party",
    "decoration", "decorations", "accessory", "accessories", "towel", "towels",
    "toiletry", "aquarium", "fish", "tank", "bird", "leashes", "mount", "mounts",
    "battery", "batteries", "solar", "light", "lights", "seed", "seeds",
    "plant", "pot", "pots", "compost", "waterfilter", "filter", "filters",
    "baking", "utensil", "utensils", "ice", "tray", "trays", "brush", "brushes",
    "microfiber", "cloth", "cloths", "shower", "bath", "bathmat", "bathmats",
    "curtains", "wall", "furniture", "decor", "deodorant", "toothpaste",
    "toothbrush", "razor", "razors", "shaver", "shavers", "floss", "mouthwash",
    "soap", "bodywash", "hygiene", "toiletry", "toiletries", "comb", "hairbrush",
    "nailclipper", "nailclippers", "cottonswabs", "cottonpads", "wipes", "sponge",
    "sponges", "trashbag", "trashbags", "papertowel", "papertowels", "toiletpaper",
    "tissue", "tissues", "dishsoap", "dishwasher", "foil", "wrap", "bag", "bags",
}

# Scores are independent dimensions. Affiliate fit stays zero until an actual
# program/product route is verified; one Trends feed is weak evidence.
BUYER_INTENT = {
    "best": 28, "top": 24, "review": 35, "reviews": 35, "buy": 40,
    "buying": 30, "purchase": 35, "compare": 30, "comparison": 28,
    "alternative": 28, "alternatives": 28, "vs": 24, "deal": 32,
    "deals": 32, "sale": 28, "discount": 28, "cheap": 22,
    "affordable": 25, "price": 22, "prices": 22, "gift": 25, "gifts": 25,
    "worth": 12, "under": 12,
}
BUYER_PHRASES = {
    "worth buying": 35, "best for": 24, "top rated": 32,
    "buying guide": 32, "gift ideas": 25, "gift guide": 28,
    "what to buy": 30, "which one": 20,
}
CONTEXT_WORDS = {
    "score", "scores", "match", "matches", "prediction", "symptoms", "variant",
    "news", "election", "bowl", "playoff", "playoffs", "quarterfinal",
    "semifinal", "championship", "touchdown", "kickoff", "coach", "stadium",
    "athletics", "injury", "trade", "roster", "standings",
}
CONTEXT_PHRASES = (
    "where to watch", "what channel", "live stream", "live streaming",
    "game today", "calling today", "box score", "final score", "schedule",
)
INFORMATION_WORDS = {"how", "why", "ideas", "tips", "guide", "tutorial", "explained"}
SPORTS_CONTEXT_WORDS = {"football", "basketball", "baseball", "soccer", "hockey", "tennis", "golf", "rugby", "cricket", "volleyball", "wrestling", "nascar", "formula", "racing", "athletics"}
SEASONAL_WORDS = {
    "winter", "summer", "spring", "fall", "autumn", "holiday", "christmas",
    "halloween", "easter", "valentines", "thanksgiving", "backtoschool",
}




def _numeric_value(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, dict):
        for key in ("value", "interest", "relative_interest", "score", "count"):
            if isinstance(value.get(key), (int, float)):
                return float(value[key])
    return None


def _trend_evidence(evidence: list[dict]) -> dict:
    """Extract documented growth and within-series direction without mixing markets."""
    growth_values = []
    period_changes = []
    accelerations = []
    series_point_count = 0
    growth_keys = {
        "pct_growth_wow", "pct_growth_mom", "pct_growth_yoy", "pct_change_mom",
        "percent_growth_wow", "percent_growth_mom", "percent_growth_yoy",
    }

    def collect_growth(node):
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            if key in growth_keys and isinstance(value, (int, float)) and not isinstance(value, bool):
                growth_values.append(max(-100.0, min(100.0, float(value))))
            elif isinstance(value, dict):
                collect_growth(value)

    for entry in evidence:
        if not isinstance(entry, dict):
            continue
        metadata = entry.get("metadata") or {}
        if not isinstance(metadata, dict):
            continue
        # Category outbound-click momentum is scored in its own dimension
        # below; exclude it here to avoid counting the same signal twice.
        growth_metadata = dict(metadata)
        metrics = growth_metadata.get("metrics")
        if isinstance(metrics, dict):
            metrics = dict(metrics)
            outbound = metrics.get("OUTBOUND_CLICK")
            if isinstance(outbound, dict):
                outbound = dict(outbound)
                outbound.pop("pct_change_mom", None)
                metrics["OUTBOUND_CLICK"] = outbound
            growth_metadata["metrics"] = metrics
        highlights = growth_metadata.get("metrics_highlights")
        if isinstance(highlights, dict):
            highlights = dict(highlights)
            outbound = highlights.get("outbound_clicks")
            if isinstance(outbound, dict):
                outbound = dict(outbound)
                outbound.pop("pct_change_mom", None)
                highlights["outbound_clicks"] = outbound
            growth_metadata["metrics_highlights"] = highlights
        collect_growth(growth_metadata)
        raw_series = metadata.get("time_series")
        points = []
        if isinstance(raw_series, dict):
            for key, value in sorted(raw_series.items(), key=lambda item: str(item[0])):
                number = _numeric_value(value)
                if number is not None:
                    points.append((str(key), number))
        elif isinstance(raw_series, list):
            for index, value in enumerate(raw_series):
                number = _numeric_value(value)
                if number is not None:
                    points.append((str(index), number))
        # Calculate direction only inside one source series. Never compare the
        # final point of one market's series with the first point of another.
        if len(points) >= 2:
            series_point_count += len(points)
            changes = [
                current[1] - previous[1]
                for previous, current in zip(points, points[1:])
            ]
            period_changes.extend(changes)
            accelerations.extend(
                current - previous
                for previous, current in zip(changes, changes[1:])
            )

    average_growth = sum(growth_values) / len(growth_values) if growth_values else None
    average_period_change = (
        sum(period_changes) / len(period_changes) if period_changes else None
    )
    average_acceleration = (
        sum(accelerations) / len(accelerations) if accelerations else None
    )
    positive_ratio = (
        sum(1 for change in period_changes if change > 0) / len(period_changes)
        if period_changes else None
    )
    flat_series = bool(period_changes) and all(abs(change) <= 0.1 for change in period_changes)
    consistency_score = (
        0.0 if flat_series else
        max(-10.0, min(10.0, (positive_ratio - 0.5) * 20))
        if positive_ratio is not None else 0.0
    )
    growth_score = (
        max(-10.0, min(10.0, average_growth * 0.10))
        if average_growth is not None else 0.0
    )
    acceleration_score = (
        max(-5.0, min(5.0, average_acceleration * 0.25))
        if average_acceleration is not None else 0.0
    )
    trend_score = growth_score + consistency_score + acceleration_score

    if period_changes:
        if all(abs(change) <= 0.1 for change in period_changes):
            direction = "stable"
        elif positive_ratio is not None and positive_ratio >= 0.60:
            direction = "rising"
        elif positive_ratio is not None and positive_ratio <= 0.40:
            direction = "declining"
        else:
            direction = "mixed"
    elif average_growth is not None and average_growth > 0:
        direction = "rising"
    elif average_growth is not None and average_growth < 0:
        direction = "declining"
    elif average_growth is not None:
        direction = "stable"
    else:
        direction = "insufficient history"

    if average_acceleration is None:
        acceleration_direction = "insufficient history"
    elif average_acceleration > 0.1:
        acceleration_direction = "accelerating"
    elif average_acceleration < -0.1:
        acceleration_direction = "decelerating"
    else:
        acceleration_direction = "steady"

    return {
        "trend_growth_score": round(growth_score, 2),
        "trend_consistency_score": round(consistency_score, 2),
        "trend_acceleration_score": round(acceleration_score, 2),
        "trend_score_adjustment": round(trend_score, 2),
        "average_observed_growth_pct": round(average_growth, 2) if average_growth is not None else None,
        "average_period_change": round(average_period_change, 3) if average_period_change is not None else None,
        "average_observed_acceleration": round(average_acceleration, 3) if average_acceleration is not None else None,
        "positive_period_ratio": round(positive_ratio, 3) if positive_ratio is not None else None,
        "trend_series_points": series_point_count,
        "trend_direction": direction,
        "trend_acceleration": acceleration_direction,
    }



def _pinterest_outbound_click_evidence(evidence: list[dict]) -> dict:
    """Extract category-level Pinterest momentum, never JRC Pin-level clicks.

    Qualified related searches carry the parent category's aggregate metrics
    under category_metrics and are the records attached to product opportunities.
    """
    changes = []
    for entry in evidence:
        if not isinstance(entry, dict):
            continue
        metadata = entry.get("metadata") or {}
        if not isinstance(metadata, dict):
            continue
        record_type = metadata.get("record_type")
        source = entry.get("source")
        if record_type == "pinterest_shopping_category":
            if source != "Pinterest Shopping Categories API":
                continue
            metric_sets = [metadata.get("metrics"), metadata.get("metrics_highlights")]
        elif record_type == "pinterest_category_related_search":
            if source != "Pinterest Trends API":
                continue
            metric_sets = [metadata.get("category_metrics"), metadata.get("metrics_highlights")]
        else:
            continue
        value = None
        for metrics in metric_sets:
            if not isinstance(metrics, dict):
                continue
            outbound = metrics.get("OUTBOUND_CLICK") or metrics.get("outbound_clicks") or {}
            if isinstance(outbound, dict):
                value = outbound.get("pct_change_mom")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                break
            value = None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            changes.append(max(-100.0, min(100.0, float(value))))

    average = sum(changes) / len(changes) if changes else None
    # Keep this a modest ranking nudge: Pinterest category clicks are not
    # product-specific clicks, conversions, or proof of sales.
    score = max(-5.0, min(5.0, average * 0.05)) if average is not None else 0.0
    return {
        "pinterest_category_outbound_click_mom_pct": round(average, 2) if average is not None else None,
        "pinterest_outbound_click_evidence_count": len(changes),
        "pinterest_outbound_click_score": round(score, 2),
    }


def score_with_evidence(
    base_score: float,
    explanation: dict,
    evidence: list[dict],
    observed_now: datetime | None = None,
) -> tuple[float, dict]:
    """Adjust the heuristic using source diversity and recency of observations.

    Recency means when JRC last observed a signal, not search volume or sales.
    Source labels are not proof of independent providers.
    """
    updated = dict(explanation)
    sources = {
        str(entry.get("source") or "").strip().casefold()
        for entry in evidence if isinstance(entry, dict) and str(entry.get("source") or "").strip()
    }
    diversity_score = min(80, 20 + max(0, len(sources) - 1) * 25)
    reference_time = observed_now or datetime.now(timezone.utc)
    observed_dates = []
    for entry in evidence:
        if not isinstance(entry, dict):
            continue
        raw_date = entry.get("last_seen_at") or entry.get("observed_at") or entry.get("first_seen_at")
        if not raw_date:
            continue
        try:
            parsed = datetime.fromisoformat(str(raw_date).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            if parsed <= reference_time:
                observed_dates.append(parsed.astimezone(timezone.utc))
        except (TypeError, ValueError):
            continue
    freshness_score = 0
    latest_age_days = None
    if observed_dates:
        latest_age_days = max(0, (reference_time - max(observed_dates)).total_seconds() / 86400)
        freshness_score = 20 if latest_age_days <= 7 else 12 if latest_age_days <= 30 else 5 if latest_age_days <= 90 else 0
    evidence_quality = min(100, diversity_score + freshness_score)
    prior_quality = float(updated.get("evidence_quality_score", 20))
    trend = _trend_evidence(evidence)
    outbound_clicks = _pinterest_outbound_click_evidence(evidence)
    adjusted = round(max(0, min(100,
        float(base_score) + (evidence_quality - prior_quality) * 0.10
        + trend["trend_score_adjustment"]
        + outbound_clicks["pinterest_outbound_click_score"]
    )), 1)
    updated.update(trend)
    updated.update(outbound_clicks)
    updated["evidence_quality_score"] = evidence_quality
    updated["distinct_source_types"] = len(sources)
    updated["evidence_freshness_score"] = freshness_score
    updated["latest_observation_age_days"] = round(latest_age_days, 1) if latest_age_days is not None else None
    updated["commercial_score"] = adjusted
    updated["limitations"] = (
        str(updated.get("limitations") or "")
        + " Evidence freshness measures time since JRC last observed a signal, not current demand, "
        "search volume, product sales, independent-provider validation, or affiliate eligibility."
    ).strip()
    return adjusted, updated



def qualify_trend_led_market(
    source: str,
    metadata: dict,
    explanation: dict,
    niche: str | None,
) -> tuple[str | None, dict]:
    """Promote product-category trend evidence without requiring 'best/buy' wording.

    Pinterest shopping-category rankings are already commercial-context signals.
    Pinterest trend keywords qualify only when they identify a recognizable
    product in a known consumer category. Growth size is evidence, not a hard
    threshold: repeated observations and direction are evaluated separately.
    """
    if niche:
        return niche, explanation

    categories = explanation.get("matched_categories") or []
    products = explanation.get("product_terms") or []
    if explanation.get("context_flags") or explanation.get("context_phrases"):
        return None, explanation
    record_type = str((metadata or {}).get("record_type") or "")
    source = str(source or "")

    category_signal = (
        source == "Pinterest Shopping Categories API"
        and record_type == "pinterest_shopping_category"
        and bool(categories)
    )
    product_trend_signal = (
        source == "Pinterest Trends API"
        and record_type in {
            "pinterest_category_related_search",
            "pinterest_featured_related_search",
            "pinterest_trending_keyword",
        }
        and bool(categories)
        and bool(products)
    )
    google_product_trend_signal = (
        source == "Google Trends RSS"
        and bool(categories)
        and bool(products)
    )
    if not (category_signal or product_trend_signal or google_product_trend_signal):
        return None, explanation

    updated = dict(explanation)
    updated["qualified"] = True
    updated["qualification_mode"] = "trend_led_market_watch"
    updated["qualification_reason"] = (
        "Recognized Pinterest shopping category; monitor its engagement, outbound-click, "
        "save, and historical direction signals without requiring buyer-intent wording."
        if category_signal else
        "Recognizable consumer product in a Google or Pinterest trend signal; "
        "retain it as an early market lead even without explicit 'best' or 'buy' wording."
    )
    updated["limitations"] = (
        str(updated.get("limitations") or "")
        + " Trend-led qualification is a research watchlist decision, not proof of product sales, "
        "conversion, or affiliate eligibility."
    ).strip()
    return str(categories[0]), updated

def score_term(term: str) -> tuple[float, str, dict, str | None]:
    """Return (commercial score, opportunity type, explanation, qualified niche)."""
    normalized = re.sub(r"\s+", " ", term.lower()).strip()
    words = set(re.findall(r"[a-z0-9]+", normalized))
    matched_niches = [
        niche for niche, terms in NICHE_TERMS.items()
        if words.intersection(terms)
    ]
    context_flags = sorted(words.intersection(CONTEXT_WORDS))
    context_phrases = [phrase for phrase in CONTEXT_PHRASES if phrase in normalized]

    buyer_score = sum(value for word, value in BUYER_INTENT.items() if word in words)
    buyer_score += sum(value for phrase, value in BUYER_PHRASES.items() if phrase in normalized)
    buyer_score = min(100, buyer_score)

    product_matches = sorted(words.intersection(PRODUCT_TERMS))
    product_fit = 85 if product_matches else (45 if matched_niches else 0)
    if "gift" in words or "gifts" in words:
        product_fit = max(product_fit, 55)

    content_potential = 35
    if buyer_score:
        content_potential += 25
    if words.intersection({"ideas", "guide", "compare", "comparison", "review", "reviews", "tips"}):
        content_potential += 20
    if product_matches:
        content_potential += 15
    content_potential = min(100, content_potential)

    # Google Trends RSS is one discovery source, not independent corroboration.
    evidence_quality = 20
    affiliate_fit = 0  # unknown until a real program route is checked
    commercial_score = round(
        buyer_score * 0.35
        + product_fit * 0.25
        + affiliate_fit * 0.20
        + evidence_quality * 0.10
        + content_potential * 0.10,
        1,
    )

    sports_context_flags = sorted(words.intersection(SPORTS_CONTEXT_WORDS))
    blocked = bool(context_flags or context_phrases or (sports_context_flags and buyer_score < 25))
    qualified = bool(
        matched_niches
        and buyer_score >= 25
        and product_fit >= 55
        and not blocked
    )
    seasonal = bool(words.intersection(SEASONAL_WORDS))
    informational = bool(words.intersection(INFORMATION_WORDS))
    kind = "seasonal" if seasonal else ("informational" if informational and not buyer_score else "evergreen")
    niche = matched_niches[0] if qualified else None

    if blocked:
        reason = "News, sports, event, or broadcast context detected; retained as raw research only."
    elif not matched_niches:
        reason = "No known consumer-product category matched; retained as an unclassified signal."
    elif buyer_score < 25:
        reason = "No strong explicit shopping-intent language; category interest alone is not an opportunity."
    elif product_fit < 55:
        reason = "No recognizable purchasable product identified."
    else:
        reason = "Explicit shopping intent and a recognizable product/category matched; product and affiliate verification are still required."

    explanation = {
        "method": "commercial-intent multi-dimension heuristic v1.0",
        "qualified": qualified,
        "matched_categories": matched_niches,
        "buyer_intent_score": buyer_score,
        "product_fit_score": product_fit,
        "affiliate_fit_score": affiliate_fit,
        "affiliate_route_status": "unverified",
        "evidence_quality_score": evidence_quality,
        "content_potential_score": content_potential,
        "commercial_score": commercial_score,
        "product_terms": product_matches,
        "context_flags": context_flags,
        "context_phrases": context_phrases,
        "qualification_reason": reason,
        "limitations": (
            "Google Trends RSS supplies a single trend signal, not search volume, proof of sales, "
            "verified product availability, affiliate eligibility, or independent corroboration. "
            "Affiliate fit remains unverified until checked against a real program."
        ),
    }
    return commercial_score, kind, explanation, niche
