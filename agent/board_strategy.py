"""Deterministic Pinterest board taxonomy for JRC Pins."""
from __future__ import annotations

import re
from content_pipeline import clean_topic


def normalize_board_name(value: str) -> str:
    """Normalize board names for case/punctuation-insensitive exact matching."""
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def board_for_topic(topic: str) -> str:
    """Choose a small, reusable public board taxonomy from the Pin topic."""
    value = str(topic or "").casefold()
    if any(word in value for word in ("gift", "gifts", "present", "stocking stuffer")):
        if any(word in value for word in ("women", "woman", "mom", "mother", "wife", "her")):
            return "Gift Ideas for Women"
        if any(word in value for word in ("men", "man", "dad", "father", "husband", "him")):
            return "Gift Ideas for Men"
        if any(word in value for word in ("kids", "children", "child", "teen")):
            return "Gift Ideas for Kids"
        return "Gift Ideas"
    if any(word in value for word in ("work glove", "workwear", "construction", "tool", "drill", "saw", "safety vest")):
        return "Work Gear & Tools"
    if any(word in value for word in ("dog", "cat", "pet", "puppy", "kitten")):
        return "Pet Essentials"
    if any(word in value for word in ("kitchen", "cookware", "blender", "air fryer", "coffee maker", "lunch bag", "food storage")):
        return "Kitchen Finds"
    if any(word in value for word in ("home", "storage", "organizer", "shelf", "lamp", "bedding", "furniture")):
        return "Home & Organization"
    if any(word in value for word in ("skincare", "skin care", "makeup", "serum", "shampoo", "beauty", "hair care")):
        return "Beauty & Self-Care"
    if any(word in value for word in ("headphone", "earbud", "phone", "laptop", "keyboard", "monitor", "gaming", "tech")):
        return "Tech & Everyday Gadgets"
    if any(word in value for word in ("shoe", "shoes", "boot", "boots", "sneaker", "sock", "socks", "clothing", "fashion", "apparel")):
        return "Style & Everyday Essentials"
    if any(word in value for word in ("fitness", "exercise", "hiking", "camping", "outdoor", "running", "bike")):
        return "Fitness & Outdoor Gear"
    return "Everyday Buying Guides"


def board_description(board_name: str) -> str:
    return f"JRC shopping guides and useful finds about {board_name.casefold()}. Compare details and check current information before buying."
