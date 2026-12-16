"""Market-aware Pinterest board routing for JRC Market Hunter.

The first three boards are user-confirmed account boards. New market clusters get
clear proposed public-board names and descriptions instead of being forced into
an unrelated existing board.
"""
from __future__ import annotations

import re

KNOWN_EXISTING_BOARDS = (
    "Construction Gear That Works",
    "Small Space Home Organization",
    "Affordable Home Upgrades & Decor",
)

BOARD_DESCRIPTIONS = {
    "Construction Gear That Works": "Practical construction gear, work gloves, jobsite essentials, and tools selected for real work conditions.",
    "Small Space Home Organization": "Space-saving storage, compact organizers, and practical ways to make small rooms, closets, and homes work better.",
    "Affordable Home Upgrades & Decor": "Budget-friendly home improvements, renter-friendly upgrades, and affordable decor ideas that make a home feel more finished.",
    "Gift Ideas for Women": "Useful, thoughtful gift ideas for women, with options across occasions, interests, and practical budgets.",
    "Gift Ideas for Men": "Useful, thoughtful gift ideas for men, with options across occasions, interests, and practical budgets.",
    "Gift Ideas for Kids": "Age-aware gift inspiration for kids, focused on useful, fun, and practical ideas.",
    "Gift Ideas": "Practical gift inspiration, occasion ideas, and useful finds for different people and budgets.",
    "Dog Beds & Pet Comfort": "Dog beds and pet comfort products, with practical comparisons of sizing, support, materials, and care.",
    "Insulated Lunch Bags & Coolers": "Insulated lunch bags, food carriers, and compact coolers for work, school, travel, and everyday use.",
    "Walking Shoes & Comfort Footwear": "Walking shoes and comfort footwear, with practical comparisons of fit, cushioning, traction, and everyday support.",
    "Winter Gloves & Cold-Weather Gear": "Winter gloves and cold-weather accessories for work, commuting, outdoor activities, and everyday use.",
    "Kitchen & Meal Prep Essentials": "Useful kitchen tools, meal-prep gear, and everyday appliances with practical buying comparisons.",
    "Travel Organizers & Accessories": "Travel organizers and compact accessories that help keep luggage, toiletries, and everyday travel items organized.",
    "Everyday Tech & Accessories": "Useful everyday technology and accessories, with compatibility, setup, comfort, and value in mind.",
    "Beauty & Personal Care Finds": "Beauty and personal-care products, with practical comparisons of ingredients, materials, routine fit, and value.",
    "Outdoor & Fitness Gear": "Outdoor and fitness gear for hiking, camping, exercise, and active everyday use.",
    "Everyday Buying Guides": "Practical shopping guides for useful products that do not yet fit one of JRC's established market boards.",
}

BOARD_ALIASES = {
    "Construction Gear That Works": ("construction gear", "work gear", "workwear", "tools for work", "work tools", "work essentials", "work gloves"),
    "Small Space Home Organization": ("small space organization", "small space home organization", "home organization", "small home storage", "closet organization", "compact storage"),
    "Affordable Home Upgrades & Decor": ("affordable home decor", "budget home upgrades", "home upgrades", "home decor", "affordable decor"),
    "Gift Ideas for Women": ("gifts for women", "gift ideas for her", "gifts for her", "women gift ideas", "womens gifts", "womens gift ideas", "gift ideas women"),
    "Gift Ideas for Men": ("gifts for men", "gift ideas for him", "gifts for him", "men gift ideas", "mens gifts", "mens gift ideas", "gift ideas men"),
    "Gift Ideas for Kids": ("gifts for kids", "gift ideas for children", "kids gift ideas", "childrens gifts", "kids presents"),
    "Gift Ideas": ("gift inspiration", "gift guides", "gift ideas"),
    "Dog Beds & Pet Comfort": ("pet essentials", "pet products", "pet supplies", "dog and cat essentials"),
    "Insulated Lunch Bags & Coolers": ("lunch bags", "cooler bags", "food carriers"),
    "Walking Shoes & Comfort Footwear": ("walking shoes", "comfort shoes", "everyday footwear"),
    "Winter Gloves & Cold-Weather Gear": ("winter gloves", "cold weather gear", "cold-weather accessories"),
    "Kitchen & Meal Prep Essentials": ("kitchen finds", "kitchen products", "kitchen essentials", "kitchen gadgets", "meal prep"),
    "Travel Organizers & Accessories": ("travel organizers", "travel accessories", "travel organization"),
    "Everyday Tech & Accessories": ("tech gadgets", "everyday tech", "technology finds"),
    "Beauty & Personal Care Finds": ("beauty products", "self care", "beauty and skincare"),
    "Outdoor & Fitness Gear": ("outdoor gear", "fitness essentials", "hiking gear"),
    "Everyday Buying Guides": ("buying guides", "shopping guides", "everyday finds"),
}


def normalize_board_name(value: str) -> str:
    """Normalize board names for case/punctuation-insensitive exact matching."""
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def board_match_names(canonical_name: str) -> set[str]:
    """Return exact normalized aliases for an existing board, avoiding fuzzy matches."""
    aliases = BOARD_ALIASES.get(canonical_name, ())
    return {normalize_board_name(canonical_name), *(normalize_board_name(alias) for alias in aliases)}


def board_plan_for_topic(topic: str, existing_boards: list[str] | tuple[str, ...] | None = None) -> dict:
    """Return the exact board to use or create for a commercial market topic.

    With no live account inventory, use only the three boards the owner has
    confirmed. Supplying an inventory lets the report verify actual account
    boards without changing the deterministic market-to-board recommendation.
    """
    value = re.sub(r"\\s+", " ", str(topic or "")).casefold()
    if re.search(r"\\b(?:gift|gifts|present|stocking stuffer)\\b", value):
        if re.search(r"\\b(?:women|woman|mom|mother|wife|her)\\b", value):
            target = "Gift Ideas for Women"
        elif re.search(r"\\b(?:men|man|dad|father|husband|him)\\b", value):
            target = "Gift Ideas for Men"
        elif re.search(r"\\b(?:kids|children|child|teen)\\b", value):
            target = "Gift Ideas for Kids"
        else:
            target = "Gift Ideas"
        rationale = "The opportunity is explicitly gift-led; keep gift audiences together on a relevant board."
    elif re.search(r"\\b(?:work glove|work gloves|workwear|construction|jobsite|tool|tools|drill|saw|safety vest)\\b", value):
        target = "Construction Gear That Works"
        rationale = "This directly matches the existing construction and work-gear board."
    elif re.search(r"\\b(?:small space|closet|pantry|storage|organizer|organization|organizing|shelf|space saving)\\b", value):
        target = "Small Space Home Organization"
        rationale = "This directly matches the existing small-space organization board."
    elif re.search(r"\\b(?:home upgrade|home decor|decor|room makeover|renter friendly|lighting|bedding|furniture)\\b", value):
        target = "Affordable Home Upgrades & Decor"
        rationale = "This directly matches the existing affordable home-upgrades and decor board."
    elif re.search(r"\\b(?:dog|puppy|pet|cat|kitten)\\b", value):
        target = "Dog Beds & Pet Comfort"
        rationale = "Pet products form a distinct shopping audience and deserve their own relevant board."
    elif re.search(r"\\b(?:lunch bag|lunch bags|cooler bag|cooler bags|food carrier)\\b", value):
        target = "Insulated Lunch Bags & Coolers"
        rationale = "Lunch carriers and compact coolers are a focused product market, not general kitchen content."
    elif re.search(r"\\b(?:walking shoe|walking shoes|shoe|shoes|boot|boots|sneaker|sneakers|footwear)\\b", value):
        target = "Walking Shoes & Comfort Footwear"
        rationale = "Footwear is a distinct buying category; do not bury it in a generic style board."
    elif re.search(r"\\b(?:winter glove|winter gloves|cold weather|thermal glove|heated glove)\\b", value):
        target = "Winter Gloves & Cold-Weather Gear"
        rationale = "Cold-weather gloves are a specific seasonal product market separate from construction gear."
    elif re.search(r"\\b(?:kitchen|cookware|blender|air fryer|coffee maker|food storage|meal prep|mixer)\\b", value):
        target = "Kitchen & Meal Prep Essentials"
        rationale = "The topic is a kitchen or meal-preparation product market."
    elif re.search(r"\\b(?:travel|luggage|jewelry organizer|toiletry|packing cube)\\b", value):
        target = "Travel Organizers & Accessories"
        rationale = "The opportunity serves a travel-organization audience."
    elif re.search(r"\\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\\b", value):
        target = "Everyday Tech & Accessories"
        rationale = "The topic is an everyday technology or accessory market."
    elif re.search(r"\\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\\b", value):
        target = "Beauty & Personal Care Finds"
        rationale = "The topic is a beauty or personal-care market."
    elif re.search(r"\\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\\b", value):
        target = "Outdoor & Fitness Gear"
        rationale = "The topic serves an outdoor or fitness shopping audience."
    else:
        cleaned = re.sub(r"^(?:best|top|cheap|affordable)\\s+", "", str(topic or "").strip(), flags=re.I)
        cleaned = re.sub(r"\\s+", " ", cleaned).strip(" -:|")
        target = (cleaned[:48].rstrip() + " Buying Guides") if cleaned else "Everyday Buying Guides"
        target = re.sub(r"\\s+", " ", target).strip()
        rationale = "No existing JRC board is a clear fit; propose a dedicated board rather than forcing an unrelated assignment."

    known = list(KNOWN_EXISTING_BOARDS if existing_boards is None else existing_boards)
    known_normalized = {normalize_board_name(name) for name in known}
    target_aliases = board_match_names(target)
    matched = next((name for name in known if normalize_board_name(name) in target_aliases), None)
    exists = bool(matched)
    description = BOARD_DESCRIPTIONS.get(target) or (
        f"Focused shopping guides and practical comparisons for {str(topic or target).strip()}. "
        "Review fit, features, materials, and current seller details before choosing."
    )
    return {
        "board_name": target,
        "action": "USE EXISTING BOARD" if exists else "CREATE PUBLIC BOARD",
        "existing_board_name": matched or "",
        "description": description,
        "rationale": rationale,
    }


def board_for_topic(topic: str) -> str:
    """Compatibility helper returning the recommended board name."""
    return board_plan_for_topic(topic)["board_name"]


def board_description(board_name: str) -> str:
    """Return a useful Pinterest board description, not generic repeated filler."""
    return BOARD_DESCRIPTIONS.get(
        board_name,
        f"Focused shopping guides and practical comparisons for {board_name}. "
        "Review fit, features, materials, and current seller details before choosing.",
    )
