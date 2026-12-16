"""Deterministic Pinterest board taxonomy for JRC Pins."""
from __future__ import annotations

import re

def normalize_board_name(value: str) -> str:
    """Normalize board names for case/punctuation-insensitive exact matching."""
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def board_for_topic(topic: str) -> str:
    """Choose a reusable board using whole-word audience and product-topic matches."""
    value = str(topic or "").casefold()
    if re.search(r"\b(?:gift|gifts|present|stocking stuffer)\b", value):
        if re.search(r"\b(?:women|woman|mom|mother|wife|her)\b", value):
            return "Gift Ideas for Women"
        if re.search(r"\b(?:men|man|dad|father|husband|him)\b", value):
            return "Gift Ideas for Men"
        if re.search(r"\b(?:kids|children|child|teen)\b", value):
            return "Gift Ideas for Kids"
        return "Gift Ideas"
    if re.search(r"\b(?:work glove|work gloves|workwear|construction|tool|tools|drill|saw|safety vest)\b", value):
        return "Work Gear & Tools"
    if re.search(r"\b(?:dog|cat|pet|puppy|kitten)\b", value):
        return "Pet Essentials"
    if re.search(r"\b(?:kitchen|cookware|blender|air fryer|coffee maker|lunch bag|lunch bags|food storage)\b", value):
        return "Kitchen Finds"
    if re.search(r"\b(?:home|storage|organizer|shelf|lamp|bedding|furniture)\b", value):
        return "Home & Organization"
    if re.search(r"\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\b", value):
        return "Beauty & Self-Care"
    if re.search(r"\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\b", value):
        return "Tech & Everyday Gadgets"
    if re.search(r"\b(?:shoe|shoes|boot|boots|sneaker|sneakers|sock|socks|clothing|fashion|apparel)\b", value):
        return "Style & Everyday Essentials"
    if re.search(r"\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\b", value):
        return "Fitness & Outdoor Gear"
    return "Everyday Buying Guides"

def board_description(board_name: str) -> str:
    return f"JRC shopping guides and useful finds about {board_name.casefold()}. Compare details and check current information before buying."

BOARD_ALIASES = {
    "Gift Ideas for Women": ("gifts for women", "gift ideas for her", "gifts for her", "women gift ideas", "womens gifts", "womens gift ideas", "gift ideas women"),
    "Gift Ideas for Men": ("gifts for men", "gift ideas for him", "gifts for him", "men gift ideas", "mens gifts", "mens gift ideas", "gift ideas men"),
    "Gift Ideas for Kids": ("gifts for kids", "gift ideas for children", "kids gift ideas", "childrens gifts", "kids presents"),
    "Gift Ideas": ("gift inspiration", "gift guides", "gift ideas"),
    "Work Gear & Tools": ("work gear", "construction gear", "workwear", "tools for work", "work tools", "work essentials"),
    "Pet Essentials": ("pet products", "pet supplies", "dog and cat essentials"),
    "Kitchen Finds": ("kitchen products", "kitchen essentials", "kitchen gadgets"),
    "Home & Organization": ("home organization", "home essentials", "organizing ideas"),
    "Beauty & Self-Care": ("beauty products", "self care", "beauty and skincare"),
    "Tech & Everyday Gadgets": ("tech gadgets", "everyday tech", "technology finds"),
    "Style & Everyday Essentials": ("fashion finds", "clothing essentials", "style ideas"),
    "Fitness & Outdoor Gear": ("outdoor gear", "fitness essentials", "hiking gear"),
    "Everyday Buying Guides": ("buying guides", "shopping guides", "everyday finds"),
}


def board_match_names(canonical_name: str) -> set[str]:
    """Return exact normalized aliases for an existing board, avoiding fuzzy matches."""
    aliases = BOARD_ALIASES.get(canonical_name, ())
    return {normalize_board_name(canonical_name), *(normalize_board_name(alias) for alias in aliases)}
