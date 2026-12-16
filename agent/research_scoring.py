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
        "sunscreen", "hairdryer", "curling", "straightener",
    },
    "Fashion & Accessories": {
        "fashion", "clothing", "dress", "coat", "jacket", "boots", "shoes",
        "sneakers", "jersey", "jerseys", "handbag", "purse", "jewelry", "sunglasses", "jeans", "leggings",
        "backpack", "wallet", "belt", "socks",
    },
    "Home & Decor": {
        "home", "decor", "furniture", "bedding", "mattress", "curtain", "lamp",
        "rug", "pillow", "patio", "sofa", "couch", "blanket", "comforter",
    },
    "Kitchen & Appliances": {
        "kitchen", "coffee", "mixer", "blender", "fryer", "cookware", "pan",
        "knife", "vacuum", "espresso", "airfryer", "keurig", "toaster", "cooktop",
        "pressurecooker", "airfryer",
    },
    "Pets": {
        "pet", "dog", "puppy", "cat", "kitten", "aquarium", "leash", "crate",
        "litter", "puppies", "kittens", "dogbed", "catbed", "dogfood", "catfood",
    },
    "Tools & Workwear": {
        "tool", "drill", "saw", "gloves", "workwear", "workboot", "hardhat",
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
        "organizer", "storage", "cleaning", "mop", "shelf", "shelving", "container",
        "label", "laundry", "vacuum", "declutter",
    },
    "Toys & Gifts": {
        "gift", "gifts", "toy", "toys", "boardgame", "puzzle", "craft", "hobby",
        "lego", "doll", "stocking", "present",
    },
    "Garden & Outdoor Living": {
        "garden", "gardening", "lawn", "grill", "bbq", "firepit", "planter",
        "greenhouse", "patio", "mower", "trimmer", "sprinkler",
    },
}

# Product nouns are deliberately narrower than category hints. "Winter", "home",
# "skin", or "gaming" alone do not prove a specific purchasable product.
PRODUCT_TERMS = {
    "boots", "shoes", "sneakers", "jersey", "jerseys", "bed", "beds", "handbag", "purse", "jacket", "coat", "jeans",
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
    "sprinkler", "toy", "puzzle", "lego", "doll", "boardgame",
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
    adjusted = round(float(base_score) + (evidence_quality - prior_quality) * 0.10, 1)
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
