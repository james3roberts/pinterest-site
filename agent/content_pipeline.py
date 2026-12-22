"""Source-honest, category-aware save-first Pin copy for JRC Finds.
Drafts are market research references, not claims about individual listings.
"""
from __future__ import annotations
import re
from difflib import SequenceMatcher
from board_strategy import board_for_topic

CATEGORY_CHECKS = {
    "wallets": ("card capacity and slot layout", "overall dimensions and pocket fit", "material and edge construction", "closure and access style", "wear, care, and everyday carry needs"),
    "eyewear": ("frame fit and face measurements", "lens material and stated protection rating", "lens tint and intended light conditions", "hinge and frame construction", "case, cleaning, and care requirements"),
    "food_storage": ("container capacity and dimensions", "lid fit and sealing design", "food-contact material details", "microwave, freezer, and dishwasher guidance", "set quantity and cost per container"),
    "home_fragrance": ("fragrance format and ingredients", "room size and scent strength preferences", "wax, wick, and container details", "burn-time or use-life claims on the label", "care and fire-safety instructions"),
    "keychains": ("attachment style and hardware", "material and finish", "size, weight, and pocket fit", "personalization and engraving options", "durability and care"),
    "hair_tools": ("heat settings and control range", "barrel or plate size and styling needs", "voltage, plug, and cord compatibility", "attachments and cleaning requirements", "heat-safety features and warranty"),
    "headwear": ("head measurement and adjustability", "material, lining, and warmth", "brim shape and coverage", "care and cleaning instructions", "season and intended activity"),
    "jewelry": ("metal type and material details", "size, length, and fit", "clasp and fastening style", "finish, plating, and care", "allergy and sensitivity information from the seller"),
    "socks": ("fabric blend and material feel", "cushioning and support placement", "size range and sock height", "seam construction and toe comfort", "care instructions and pack quantity"),
    "water_filters": ("exact filter and appliance compatibility", "certification and stated contaminant reduction", "filter lifespan and replacement cost", "flow rate and capacity", "installation and maintenance requirements"),
    "solar_lights": ("stated brightness and lighting coverage", "solar charging and runtime conditions", "weather-resistance rating", "mounting, placement, and sun exposure", "battery replacement and care"),
    "stickers": ("material and adhesive type", "surface compatibility and removability", "size, finish, and cut style", "water and weather-resistance claims", "pack quantity and application instructions"),
    "books": ("subject and reader level", "edition, author, and publication date", "format and accessibility", "contents, exercises, or included materials", "reviews and return conditions"),
    "bathroom_organizers": ("overall dimensions and available space", "mounting method and wall compatibility", "moisture resistance and material", "capacity and item access", "cleaning and rust or mold care"),
    "bags": ("capacity and dimensions", "compartment layout", "materials and insulation", "cleaning and care", "carrying comfort"),
    "footwear": ("fit and available widths", "cushioning and support", "traction for the intended surface", "materials and breathability", "care and expected use"),
    "pets": ("pet size and sleeping style", "support and shape", "cover removal and cleaning", "materials and durability", "available sizes"),
    "oral_care": ("fluoride and active-ingredient details on the label", "sensitivity and whitening needs", "flavor and texture preferences", "brush or replacement-head compatibility", "package size and cost per use"),
    "personal_hygiene": ("ingredient and fragrance preferences", "skin sensitivity and intended use", "format and application preferences", "package size and refill options", "cost per use and care instructions"),
    "paper_goods": ("sheet count and sheet size", "ply and package configuration", "roll size and storage space", "intended use and durability claims", "cost per sheet and package quantity"),
    "paper_tableware": ("plate and napkin size", "material and food-contact suitability", "absorbency and intended use", "package quantity and storage", "disposal and local recycling guidance"),
    "coffee_filters": ("basket or brewer size compatibility", "filter shape and fit", "paper thickness and filtration preferences", "bleaching and material details", "filter count and cost per filter"),
    "printer_paper": ("paper size and printer compatibility", "weight and thickness", "brightness and finish", "single- or double-sided print use", "sheet count and cost per sheet"),
    "household_consumables": ("dimensions and capacity for the intended use", "material and thickness details", "closure, fit, and leak-resistance claims", "surface compatibility and cleaning needs", "package quantity and cost per unit"),
    "beauty": ("skin or hair type suitability", "ingredient and material lists", "fragrance and sensitivity preferences", "routine compatibility", "package size and cost per use"),
    "kitchen": ("capacity and dimensions", "controls and ease of use", "cleanup requirements", "counter or storage space", "included accessories and warranty"),
    "tools": ("intended task and workload", "power source and compatibility", "weight and ergonomics", "included accessories", "warranty and replacement parts"),
    "tech": ("device compatibility", "connectivity and setup", "battery or power needs", "comfort and everyday use", "warranty and support"),
    "home": ("dimensions and available space", "materials and construction", "installation or setup", "cleaning and maintenance", "storage and everyday use"),
    "gifts": ("recipient interests", "how it will be used", "personalization options", "budget and value", "shipping and return timing"),
    "baby": ("age and size suitability", "safety information and current standards", "fit and installation", "materials and cleaning", "care instructions and durability"),
    "office": ("device and software compatibility", "dimensions and workspace fit", "ergonomics and comfort", "materials and durability", "included supplies and replacement costs"),
    "automotive": ("vehicle make, model, and year fitment", "installation requirements", "material and weather resistance", "safety and visibility", "warranty and compatibility"),
    "garden": ("plant or outdoor use-case fit", "weather and material durability", "dimensions and storage", "maintenance and cleaning", "seasonal suitability and replacement parts"),
    "sports": ("sport and activity suitability", "fit and sizing", "grip and control", "materials and weather resistance", "care and expected use"),
    "music": ("instrument and equipment compatibility", "skill level and intended use", "setup and connectivity", "materials and build quality", "care and replacement parts"),
    "craft": ("project and material compatibility", "tool and supply requirements", "dimensions and quantity", "storage and cleanup", "safety and reuse"),
    "cleaning": ("surface and material compatibility", "cleaning method and effort", "storage and handling", "replacement supplies and cost", "care and safe use"),
    "food": ("capacity and portion needs", "material and food-contact suitability", "leak resistance and sealing", "cleaning and care", "storage and everyday use"),
    "pet_bed": ("pet size and sleeping style", "support and cushion construction", "cover removal and washability", "materials and durability", "fit and cleaning needs"),
    "pet_toy": ("pet size and play style", "material safety and construction", "durability and supervision needs", "cleaning and care", "toy size and suitability"),
    "dog_walking": ("leash length and width", "clip and harness compatibility", "material strength and weather resistance", "visibility and handling", "cleaning and storage"),
    "cat_litter": ("litter type and box compatibility", "box dimensions and entry height", "dust and tracking", "odor management and cleanup", "replacement and maintenance needs"),
    "aquarium": ("tank size and equipment compatibility", "filtration and water-flow needs", "material and electrical safety", "species and setup suitability", "cleaning and maintenance"),
    "bird": ("bird size and cage suitability", "material safety and spacing", "feeder and perch compatibility", "cleaning and maintenance", "durability and placement"),
    "pet": ("species and size suitability", "material safety and construction", "fit and compatibility", "cleaning and care", "durability and replacement needs"),
    "camping": ("packed weight and dimensions", "weather and temperature suitability", "setup and pack-down effort", "materials and durability", "storage and repair needs"),
    "hiking": ("fit and sizing", "weight and packability", "weather protection and traction", "materials and durability", "care and trail suitability"),
    "fishing": ("target species and fishing style", "rod, reel, and line compatibility", "lure or tackle type", "materials and corrosion resistance", "conditions and storage"),
    "cycling": ("bike type and component compatibility", "fit and sizing", "visibility and safety features", "weather resistance and durability", "installation and maintenance"),
    "pickleball": ("skill level and play style", "paddle weight and grip", "ball type and court surface", "materials and durability", "bag and accessory fit"),
    "golf": ("club or equipment fit", "size and material selection", "course and practice use", "compatibility with existing gear", "care and storage"),
    "soccer": ("sport and activity suitability", "ball size and age suitability", "surface and playing conditions", "material and construction", "training or match use", "care and inflation needs"),
    "sports": ("sport and activity suitability", "fit and sizing", "materials and durability", "safety and compatibility", "care and expected use"),
    "riding_gear": ("riding gear size and fit", "protective padding and stated safety ratings", "weather and temperature suitability", "grip, mobility, and comfort", "materials, care, and return terms"),
    "general": ("fit for your needs", "materials and construction", "useful features", "care and maintenance", "total cost and warranty"),
}

def clean_topic(value: str) -> str:
    """Turn a search phrase into a readable topic without adding product claims."""
    topic = re.sub(r"\s+", " ", str(value or "")).strip(" -:|")
    topic = re.sub(r"^(?:best|top|cheap|affordable)\s+", "", topic, flags=re.I)
    topic = re.sub(r"\s+(?:reviews?|buying guide|comparison|on reddit|reddit)$", "", topic, flags=re.I)
    topic = re.sub(r"\s+(?:in the uk|uk|australia|canada|usa)$", "", topic, flags=re.I)
    topic = re.sub(r"\s+(?:to buy|for sale)$", "", topic, flags=re.I)
    return topic[:70].strip() or "Products Worth Comparing"


UNUSABLE_TOPIC_CONTEXT = {
    "whatsapp", "cs2", "roblox", "minecraft", "tiktok", "instagram",
    "facebook", "discord", "youtube", "reddit", "twitter", "streaming",
}


def is_usable_market_term(value: str) -> bool:
    """Reject platform, local-search, geography, source, and stale-promotion noise."""
    raw = re.sub(r"\s+", " ", str(value or "")).strip().casefold()
    words = set(re.findall(r"[a-z0-9]+", raw))
    if not words or words.intersection(UNUSABLE_TOPIC_CONTEXT):
        return False
    blocked_phrases = (
        r"\bnear me\b", r"\bnearby\b", r"\bwhere to buy\b",
        r"\b(?:shop|shops|store|stores)\s+near\b",
        r"\b(?:uk|united kingdom|australia|canada|usa|united states)\b",
        r"\b(?:wirecutter|reviews?|review)\b",
        r"\b(?:black friday|cyber monday|clearance)\b",
    )
    return not any(re.search(pattern, raw) for pattern in blocked_phrases)


def is_usable_daily_pin_draft(draft: dict) -> bool:
    """Small deterministic quality gate before a draft can reach the review queue."""
    title = re.sub(r"\s+", " ", str(draft.get("title") or "")).strip()
    description = re.sub(r"\s+", " ", str(draft.get("description") or "")).strip()
    angle = str(draft.get("creative_angle") or "").strip()
    keywords = draft.get("keywords") or []
    if not (20 <= len(title) <= 100 and 70 <= len(description) <= 500 and angle):
        return False
    if not isinstance(keywords, list) or not keywords:
        return False
    market_term = str(angle).split(" — ", 1)[-1]
    if not is_usable_market_term(market_term):
        return False
    market_words = set(re.findall(r"[a-z0-9]+", market_term.casefold()))
    market_words -= {"the", "for", "and", "with", "from", "your", "best", "cheap", "under"}
    title_words = set(re.findall(r"[a-z0-9]+", title.casefold()))
    description_words = set(re.findall(r"[a-z0-9]+", description.casefold()))
    if market_words and (
        not market_words.intersection(title_words)
        or not market_words.intersection(description_words)
    ):
        return False
    if title.casefold() in description.casefold():
        return False
    return True

def is_riding_gear(topic: str) -> bool:
    """Clothing and protection worn on a motorcycle, as opposed to vehicle parts."""
    value = str(topic or "").casefold()
    return bool(re.search(r"\b(?:motorcycle|motorbike|dirt bike)\b", value)
                and re.search(r"\b(?:gloves?|helmets?|jackets?|boots?|pants|vests?|goggles|balaclavas?|gear)\b", value))


def category_checks(topic: str) -> tuple[str, ...]:
    value = topic.casefold()
    if is_riding_gear(value):
        return CATEGORY_CHECKS["riding_gear"]
    if any(term in value for term in ("wallet", "wallets", "card case", "card holder")):
        return CATEGORY_CHECKS["wallets"]
    if any(term in value for term in ("glasses", "sunglasses", "eyewear")):
        return CATEGORY_CHECKS["eyewear"]
    if any(term in value for term in ("food storage", "food container", "storage container")):
        return CATEGORY_CHECKS["food_storage"]
    if any(term in value for term in ("home fragrance", "candles", "candle", "wax melts")):
        return CATEGORY_CHECKS["home_fragrance"]
    if any(term in value for term in ("keychain", "key ring")):
        return CATEGORY_CHECKS["keychains"]
    if any(term in value for term in ("hair tool", "hair tools", "curling iron", "hair dryer", "straightener", "styling brush")):
        return CATEGORY_CHECKS["hair_tools"]
    if any(term in value for term in ("headwear", "hat", "hats", "beanie", "cap")):
        return CATEGORY_CHECKS["headwear"]
    if any(term in value for term in ("jewelry", "jewellery", "charms", "charm", "pendant", "watch", "watches")):
        return CATEGORY_CHECKS["jewelry"]
    if any(term in value for term in ("sock", "socks")):
        return CATEGORY_CHECKS["socks"]
    if any(term in value for term in ("water filter", "water filters", "pitcher filter", "faucet filter")):
        return CATEGORY_CHECKS["water_filters"]
    if any(term in value for term in ("solar light", "solar lights", "landscape lighting")):
        return CATEGORY_CHECKS["solar_lights"]
    if any(term in value for term in ("sticker", "stickers", "vinyl decal", "vinyl decals")):
        return CATEGORY_CHECKS["stickers"]
    if any(term in value for term in ("book", "books", "workbook", "textbook", "learning book")):
        return CATEGORY_CHECKS["books"]
    if any(term in value for term in ("bathroom organizer", "bathroom organizers", "under sink organizer", "under-sink organizer")):
        return CATEGORY_CHECKS["bathroom_organizers"]
    if any(term in value for term in ("toothpaste", "toothbrush", "toothbrushes", "floss", "mouthwash", "oral care", "dental care")):
        return CATEGORY_CHECKS["oral_care"]
    if any(term in value for term in ("deodorant", "razor", "razors", "shaver", "shavers", "shaving", "toiletries", "hygiene", "body wash", "soap", "cotton swab", "cotton pad", "wipes", "hairbrush", "comb")):
        return CATEGORY_CHECKS["personal_hygiene"]
    if any(term in value for term in ("paper plate", "paper plates", "paper napkin", "paper napkins", "disposable tableware", "disposable plates", "disposable cups")):
        return CATEGORY_CHECKS["paper_tableware"]
    if any(term in value for term in ("coffee filter", "coffee filters")):
        return CATEGORY_CHECKS["coffee_filters"]
    if any(term in value for term in ("printer paper", "copy paper", "construction paper")):
        return CATEGORY_CHECKS["printer_paper"]
    if any(term in value for term in ("paper towel", "paper towels", "toilet paper", "tissue", "tissues", "napkin", "napkins")):
        return CATEGORY_CHECKS["paper_goods"]
    if any(term in value for term in ("trash bag", "trash bags", "garbage bag", "garbage bags", "sponge", "sponges", "scrubber", "scrubbers", "dish soap", "dishwashing", "food wrap", "storage bag", "storage bags", "foil")):
        return CATEGORY_CHECKS["household_consumables"]
    if any(term in value for term in ("dog bed", "dog beds", "cat bed", "cat beds", "pet bed", "pet beds")):
        return CATEGORY_CHECKS["pet_bed"]
    if any(term in value for term in ("pet toy", "pet toys", "dog toy", "dog toys", "cat toy", "cat toys")):
        return CATEGORY_CHECKS["pet_toy"]
    if any(term in value for term in ("dog leash", "dog leashes", "dog harness", "dog walking")):
        return CATEGORY_CHECKS["dog_walking"]
    if any(term in value for term in ("cat litter", "litter box", "litter boxes")):
        return CATEGORY_CHECKS["cat_litter"]
    if any(term in value for term in ("aquarium", "fish tank")):
        return CATEGORY_CHECKS["aquarium"]
    if any(term in value for term in ("bird supplies", "bird cage", "bird feeder", "bird care")):
        return CATEGORY_CHECKS["bird"]
    if any(term in value for term in ("dog", "puppy", "pet", "cat", "kitten")):
        return CATEGORY_CHECKS["pet"]
    if any(term in value for term in ("camping", "tent", "sleeping bag", "camp stove")):
        return CATEGORY_CHECKS["camping"]
    if any(term in value for term in ("hiking", "trail", "trekking")):
        return CATEGORY_CHECKS["hiking"]
    if any(term in value for term in ("fishing", "tackle", "fishing rod")):
        return CATEGORY_CHECKS["fishing"]
    if any(term in value for term in ("cycling", "bicycle", "bike accessories")):
        return CATEGORY_CHECKS["cycling"]
    if "pickleball" in value:
        return CATEGORY_CHECKS["pickleball"]
    if "golf" in value:
        return CATEGORY_CHECKS["golf"]
    if "soccer" in value:
        return CATEGORY_CHECKS["soccer"]
    if any(term in value for term in ("sports", "basketball", "football", "baseball", "tennis", "hunting", "kayak", "fitness", "exercise", "workout", "gym")):
        return CATEGORY_CHECKS["sports"]
    if any(term in value for term in ("baby", "stroller", "car seat", "carseat", "diaper", "crib", "toddler", "high chair")):
        return CATEGORY_CHECKS["baby"]
    if any(term in value for term in ("office", "school", "stationery", "notebook", "printer", "desk", "calculator")):
        return CATEGORY_CHECKS["office"]
    if any(term in value for term in ("automotive", "car accessory", "dashcam", "vehicle", "tire", "tyre", "motorcycle", "scooter")):
        return CATEGORY_CHECKS["automotive"]
    if any(term in value for term in ("garden", "gardening", "lawn", "patio", "mower", "planter", "greenhouse")):
        return CATEGORY_CHECKS["garden"]
    if any(term in value for term in ("sports", "soccer", "basketball", "football", "baseball", "tennis", "golf", "pickleball", "fishing", "hunting", "kayak", "cycling")):
        return CATEGORY_CHECKS["sports"]
    if any(term in value for term in ("guitar", "piano", "drum", "microphone", "amplifier", "instrument", "ukulele", "violin", "music")):
        return CATEGORY_CHECKS["music"]
    if any(term in value for term in ("craft", "hobby", "sewing", "crochet", "knitting", "beads", "resin", "scrapbook", "embroidery", "art supplies")):
        return CATEGORY_CHECKS["craft"]
    if any(term in value for term in ("cleaning", "vacuum", "mop", "detergent", "broom", "laundry", "washer", "dryer")):
        return CATEGORY_CHECKS["cleaning"]
    if any(term in value for term in ("coffee", "tea", "water bottle", "tumbler", "thermos", "food storage", "lunchbox")):
        return CATEGORY_CHECKS["food"]
    if any(term in value for term in ("lunch bag", "cooler bag", "backpack", "luggage", "travel bag", "handbag")):
        return CATEGORY_CHECKS["bags"]
    if any(term in value for term in ("shoe", "shoes", "boot", "boots", "sneaker")):
        return CATEGORY_CHECKS["footwear"]
    if any(term in value for term in ("dog", "cat", "pet", "puppy", "kitten")):
        return CATEGORY_CHECKS["pets"]
    if any(term in value for term in ("skincare", "skin care", "makeup", "serum", "shampoo", "hair", "beauty")):
        return CATEGORY_CHECKS["beauty"]
    if any(term in value for term in ("kitchen", "blender", "air fryer", "cookware", "coffee maker", "mixer")):
        return CATEGORY_CHECKS["kitchen"]
    if any(term in value for term in ("tool", "drill", "saw", "work glove", "workwear", "toolbox")):
        return CATEGORY_CHECKS["tools"]
    if any(term in value for term in ("headphone", "earbud", "phone", "laptop", "keyboard", "monitor", "gaming")):
        return CATEGORY_CHECKS["tech"]
    if any(term in value for term in ("home", "storage", "organizer", "shelf", "lamp", "bedding", "furniture")):
        return CATEGORY_CHECKS["home"]
    if any(term in value for term in ("gift", "gifts", "present", "stocking")):
        return CATEGORY_CHECKS["gifts"]
    return CATEGORY_CHECKS["general"]

def build_pin_drafts(product_title: str, max_drafts: int = 5) -> list[dict]:
    """Build up to five commercial-copy candidates for a future authorized affiliate stage.

    No destination URL is attached here. Product and affiliate verification are
    separate requirements before any commercial Pin can be activated.
    """
    topic = clean_topic(product_title)
    checks = category_checks(topic)
    checklist = "; ".join(checks[:3])
    rows = [
        ("Buying checklist", f"What to Check Before Buying {topic}",
         f"Use this {topic} checklist to compare {checks[0]}, {checks[1]}, and {checks[2]}. Check the exact product details and return policy before choosing."),
        ("Feature comparison", f"{topic}: 5 Details Worth Comparing",
         f"Comparing {topic}? Look at {checklist}. Compare current specifications from the seller rather than relying on assumptions."),
        ("Fit and use", f"How to Choose {topic} for Everyday Use",
         f"Start with how you plan to use {topic}. Compare {checks[0]}, {checks[2]}, and {checks[3]} to narrow down options that fit your needs."),
        ("Value guide", f"Shopping for {topic}? Compare More Than Price",
         f"Before choosing {topic}, consider {checks[1]}, {checks[3]}, and {checks[4]}. Check current prices and included features directly with the retailer."),
        ("Decision guide", f"A Smarter Way to Compare {topic}",
         f"Make a short list before buying {topic}: {checks[0]}, {checks[1]}, and {checks[4]}. Verify measurements, specifications, and seller policies on the live listing."),
    ]
    try:
        limit = max(1, min(len(rows), int(max_drafts)))
    except (TypeError, ValueError):
        limit = 5
    return [{
        "title": title[:100], "description": description[:500],
        "creative_angle": angle, "pin_type": "commercial", "status": "draft",
        "destination_url": None, "keywords": [topic, "shopping checklist", "product comparison"],
        "agent_generated": True, "board_name": board_for_topic(topic),
    } for angle, title, description in rows[:limit]]


def build_informational_pin_drafts(product_title: str, max_drafts: int = 2) -> list[dict]:
    """Build a separate set of save-worthy informational Pins without sales claims."""
    topic = clean_topic(product_title)
    checks = category_checks(topic)
    rows = [
        (
            "Quick reference",
            f"Before You Choose {topic}: 3 Things to Think About",
            f"Save this quick reference for {topic}. Start with {checks[0]}, {checks[1]}, and {checks[2]}. Your needs and the exact details of each option matter more than a generic ranking.",
        ),
        (
            "Planning checklist",
            f"A Simple {topic} Checklist to Save for Later",
            f"Use this checklist when researching {topic}: define how you will use it, note your must-haves, check {checks[2]}, and compare the details that matter to you. Revisit it before making a decision.",
        ),
        (
            "Common questions",
            f"Questions to Ask Yourself About {topic}",
            f"Before narrowing down {topic}, ask: where and how will I use it? What matters most about {checks[0]}? What trade-offs am I comfortable with? Write down your answers so comparisons stay focused.",
        ),
        (
            "Quick comparison",
            f"A Quick {topic} Comparison Checklist",
            f"Compare {checks[0]}, {checks[1]}, and {checks[4]} across the options you are researching. Keep the same priorities for each one so the differences are easier to see.",
        ),
        (
            "Narrow your options",
            f"How to Narrow Down Your {topic} Options",
            f"Start with your must-haves for {topic}, then compare {checks[1]}, {checks[2]}, and {checks[3]}. Remove options that do not fit your use, space, or budget.",
        ),
    ]
    try:
        limit = max(0, min(len(rows), int(max_drafts)))
    except (TypeError, ValueError):
        limit = 2
    return [{
        "title": title[:100], "description": description[:500],
        "creative_angle": angle, "pin_type": "informational", "status": "draft",
        "destination_url": None, "keywords": [topic, "tips", "checklist", "ideas"],
        "agent_generated": True, "board_name": board_for_topic(topic),
    } for angle, title, description in rows[:limit]]


def daily_title_templates(checks: tuple[str, ...]) -> list[tuple[str, str, str]]:
    """Choose headline angles that fit the actual buying decision for this market."""
    first = checks[0]
    specialized = {
        "fluoride and active-ingredient details on the label": [
            ("Label check", "{term}: What to Check on the Label", "Save this label checklist for {term}. Compare {a}, {b}, and {c} before choosing."),
            ("Routine fit", "Choosing {term} for Your Daily Routine", "Match {term} to your routine by checking {a}, {c}, and {d}. Verify the exact product label."),
            ("Replacement fit", "{term}: Ingredients, Fit, and Cost per Use", "Compare {a}, {b}, and {e} across the options you are considering."),
            ("Needs first", "How to Narrow Down {term} Options", "Start with your needs, then compare {a}, {b}, and {c}."),
        ],
        "ingredient and fragrance preferences": [
            ("Ingredient check", "{term}: Ingredients and Fragrance to Compare", "Compare {a}, {b}, and {c} before choosing a personal-care option."),
            ("Routine fit", "Finding {term} That Fits Your Routine", "Consider {a}, {c}, and {d}; check the exact ingredients and directions."),
            ("Value check", "{term}: Compare Package Size and Cost per Use", "Look beyond shelf price. Compare {a}, {d}, and {e}."),
            ("Sensitivity check", "What to Check Before Buying {term}", "Review {a}, {b}, and {c}, especially if you have specific preferences or sensitivities."),
        ],
        "sheet count and sheet size": [
            ("Size and value", "{term}: Compare Sheet Size, Ply, and Cost", "Compare {a}, {b}, and {e}; package counts and sheet dimensions can change the value."),
            ("Household fit", "Choosing {term} for Your Household", "Check {a}, {c}, and {d} against your storage space and everyday use."),
            ("Package check", "{term}: What the Package Details Tell You", "Review {a}, {b}, and {e} before comparing package prices."),
            ("Practical comparison", "How to Compare {term} Beyond the Price Tag", "Compare {a}, {c}, and {e} across packages of different sizes."),
        ],
        "plate and napkin size": [
            ("Party planning", "{term}: Sizes and Quantities to Check", "Plan around {a}, {b}, and {c}; check package quantity before buying."),
            ("Material check", "Choosing {term}: Material, Use, and Cleanup", "Compare {b}, {c}, and {e}, including disposal guidance for your area."),
            ("Quantity check", "{term}: How to Compare Pack Sizes", "Check {a}, {c}, and {e} so the pack fits your event and storage space."),
        ],
        "basket or brewer size compatibility": [
            ("Brewer fit", "{term}: Match the Filter to Your Coffee Maker", "Start with {a} and {b}, then compare {c} and {d}."),
            ("Brew preferences", "Choosing {term} for Your Brewing Style", "Compare {b}, {c}, and {d}; filter shape and material can affect fit and preference."),
            ("Cost check", "{term}: Compare Filter Count and Cost", "Check {a}, {d}, and {e} before comparing pack prices."),
        ],
        "paper size and printer compatibility": [
            ("Printer fit", "{term}: Paper Size and Printer Compatibility", "Check {a}, {b}, and {c} against your printer and print jobs."),
            ("Print quality", "Choosing {term} for the Job", "Compare {b}, {c}, and {d} for the type of documents you print."),
            ("Cost check", "{term}: Compare Sheet Count and Cost", "Review {a}, {b}, and {e}; compare cost per sheet, not just package price."),
        ],
        "fit and available widths": [
            ("Fit first", "{term}: Fit, Width, and Comfort Checklist", "Compare {a}, {b}, and {c}; fit and intended use should guide the shortlist."),
            ("Surface match", "Choosing {term} for Your Routes and Routine", "Consider {a}, {c}, and {e} for the surfaces and distances you expect."),
            ("Material check", "{term}: What to Compare Beyond Appearance", "Review {b}, {c}, and {d} before choosing."),
        ],
        "capacity and dimensions": [
            ("Size check", "{term}: Capacity and Dimensions to Compare", "Compare {a}, {b}, and {c}; check measurements against your actual space and needs."),
            ("Everyday fit", "Choosing {term} for Everyday Use", "Start with {a}, then compare {c} and {d} for your routine."),
            ("Storage check", "{term}: Will It Fit Your Space and Routine?", "Check {a}, {d}, and {e} before deciding."),
        ],
        "pet size and sleeping style": [
            ("Feature comparison", "{term}: Size, Support, and Cleaning Compared", "Match {term} to your pet by comparing {a}, {b}, and {c}."),
            ("Cleaning check", "What to Check Before Choosing {term}", "Review {a}, {c}, and {d}, especially cover removal and cleaning."),
            ("Durability check", "{term}: Materials, Support, and Care", "Compare {b}, {d}, and {e} across the options you are researching."),
        ],
        "vehicle make, model, and year fitment": [
            ("Fitment first", "{term}: Check Vehicle Fitment Before Buying", "Confirm {a}, then compare {b}, {c}, and {d}."),
            ("Installation check", "Before Installing {term}: What to Verify", "Review {a}, {b}, and {e}; confirm compatibility with your exact vehicle."),
            ("Safety and use", "{term}: Compatibility and Visibility Checklist", "Compare {a}, {c}, and {d}; do not assume a universal fit."),
        ],
        "plant or outdoor use-case fit": [
            ("Growing needs", "{term}: Match Supplies to Your Outdoor Project", "Start with {a}, then compare {b}, {c}, and {e} for your space and conditions."),
            ("Seasonal check", "What to Check Before Buying {term}", "Review {b}, {c}, and {d}; seasonal conditions and storage matter."),
            ("Space check", "{term}: Size, Storage, and Maintenance", "Compare {c}, {d}, and {e} before choosing."),
        ],
    }
    specialized.update({
        "fit and available widths": [
            ("Fit first", "{term}: Fit, Width, and Comfort Checklist", "Compare {a}, {b}, and {c}; check sizing and intended use before choosing."),
            ("Surface match", "Choosing {term} for Your Routes and Routine", "Consider {a}, {c}, and {e} for the surfaces and distances you expect."),
            ("Support check", "{term}: Support, Traction, and Materials", "Review {b}, {c}, and {d} across the options you are researching."),
        ],
        "device compatibility": [
            ("Compatibility first", "{term}: Check Compatibility Before Buying", "Start with {a}, then compare {b}, {c}, and {e}. Verify compatibility with your exact device."),
            ("Setup check", "What to Check Before Setting Up {term}", "Compare {b}, {c}, and {d}; check setup requirements and supported connections."),
            ("Everyday use", "Choosing {term} for Your Everyday Setup", "Review {a}, {c}, and {d} against the devices and routines you already use."),
        ],
        "dimensions and available space": [
            ("Space check", "{term}: Measure Before You Buy", "Compare {a}, {b}, and {e}; measure the available space before choosing."),
            ("Material check", "Choosing {term}: Size, Materials, and Care", "Review {a}, {b}, and {d} for your room and maintenance needs."),
            ("Storage fit", "{term}: Will It Fit Your Space?", "Check {a}, {c}, and {e} against your storage and everyday-use needs."),
        ],
        "intended task and workload": [
            ("Task match", "{term}: Match the Tool to the Job", "Start with {a}, then compare {b}, {c}, and {d} for the work you actually need to do."),
            ("Compatibility check", "What to Check Before Buying {term}", "Review {a}, {b}, and {e}; confirm power and accessory compatibility."),
            ("Workload check", "{term}: Capacity, Weight, and Accessories", "Compare {a}, {c}, and {d} against your expected workload."),
        ],
        "sport and activity suitability": [
            ("Activity match", "{term}: Choose Gear for Your Activity", "Compare {a}, {b}, and {c} for your sport, skill level, and playing conditions."),
            ("Fit check", "What to Compare Before Buying {term}", "Review {a}, {b}, and {d}; fit and intended use should guide your shortlist."),
            ("Use-case check", "{term}: Match the Gear to How You Play", "Compare {a}, {c}, and {e} for practice, recreation, or competition."),
        ],
        "project and material compatibility": [
            ("Project fit", "{term}: Match Supplies to Your Project", "Start with {a}, then compare {b}, {c}, and {d} for your materials and intended result."),
            ("Supply check", "What to Check Before Buying {term}", "Review {a}, {b}, and {e}; quantity and material compatibility matter."),
            ("Storage check", "{term}: Project Fit, Quantity, and Cleanup", "Compare {a}, {c}, and {d} before building your supply list."),
        ],
        "capacity and portion needs": [
            ("Capacity check", "{term}: Capacity, Portions, and Storage", "Compare {a}, {b}, and {e} for the way you prepare, serve, or store food."),
            ("Cleanup check", "Choosing {term}: What to Compare First", "Review {b}, {c}, and {d}, including food-contact and cleaning details."),
            ("Everyday fit", "{term}: Find the Right Size for Your Routine", "Start with {a}, then compare {c} and {e} for everyday use."),
        ],
        "packed weight and dimensions": [
            ("Packability check", "{term}: Weight and Packed Size to Compare", "Compare {a}, {b}, and {c}; check packed dimensions against your available space."),
            ("Weather check", "Choosing {term} for Your Conditions", "Review {b}, {c}, and {d} for the weather and setup you expect."),
            ("Setup check", "{term}: Setup, Pack-Down, and Storage", "Compare {a}, {c}, and {e} before deciding what to bring."),
        ],
        "age and size suitability": [
            ("Fit and age check", "{term}: Age, Size, and Fit to Verify", "Start with {a}, then compare {b}, {c}, and {d}. Check current manufacturer guidance."),
            ("Safety check", "What to Verify Before Choosing {term}", "Review {a}, {b}, and {c}; confirm current safety information for the exact item."),
            ("Care check", "{term}: Materials, Fit, and Cleaning", "Compare {a}, {d}, and {e}, and verify the manufacturer's care instructions."),
        ],
    });
    specialized.update({
        "card capacity and slot layout": [
            ("Carry fit", "{term}: Card Slots, Size, and Everyday Carry", "Compare {a}, {b}, and {c}; check how the wallet fits the cards and cash you actually carry."),
            ("Material check", "What to Compare When Choosing {term}", "Review {c}, {d}, and {e}; check stitching, edges, closures, and everyday wear."),
            ("Slim profile", "{term}: Compare Capacity Without Extra Bulk", "Check {a}, {b}, and {d} against your pocket space and daily carry needs."),
        ],
        "frame fit and face measurements": [
            ("Fit first", "{term}: Frame Fit and Lens Details to Check", "Compare {a}, {b}, and {c}; check the frame measurements against a pair that already fits."),
            ("Lens check", "Choosing {term}: Lens, Tint, and Use", "Review {b}, {c}, and {d}; verify any protection rating on the exact product label."),
            ("Build check", "{term}: Hinges, Materials, and Everyday Care", "Compare {a}, {d}, and {e} before choosing a frame for regular use."),
        ],
        "container capacity and dimensions": [
            ("Size check", "{term}: Capacity, Lid Fit, and Storage", "Compare {a}, {b}, and {c}; measure your shelf or fridge space before choosing."),
            ("Material check", "What to Check Before Buying {term}", "Review {b}, {c}, and {d}; verify the manufacturer's temperature and cleaning guidance."),
            ("Set value", "{term}: Compare Set Size and Cost per Container", "Check {a}, {d}, and {e}; compare the usable sizes rather than the piece count alone."),
        ],
        "fragrance format and ingredients": [
            ("Scent fit", "{term}: Format, Scent Strength, and Room Size", "Compare {a}, {b}, and {c}; match the format and scent strength to the room and your preferences."),
            ("Label check", "What to Check on {term} Labels", "Review {a}, {c}, and {e}; follow the exact product's use and safety instructions."),
            ("Value check", "{term}: Compare Size and Use Life", "Compare {b}, {c}, and {d}; check stated burn-time or use-life details on the label."),
        ],
        "attachment style and hardware": [
            ("Hardware check", "{term}: Attachment, Size, and Durability", "Compare {a}, {b}, and {c}; check that the attachment suits the keys, bag, or item you will use."),
            ("Personalization", "Choosing {term}: Finish and Personalization", "Review {b}, {c}, and {d}; check engraving or personalization limits before ordering."),
            ("Everyday carry", "{term}: What to Compare for Daily Use", "Check {a}, {c}, and {e} for comfort, wear, and practical everyday use."),
        ],
        "heat settings and control range": [
            ("Heat controls", "{term}: Heat Settings, Attachments, and Fit", "Compare {a}, {b}, and {c}; choose controls and attachments that match the styling tasks you do."),
            ("Compatibility", "What to Check Before Buying {term}", "Review {b}, {c}, and {d}; verify voltage and plug compatibility for your location."),
            ("Safety and care", "{term}: Cleaning, Heat Safety, and Warranty", "Check {a}, {d}, and {e}; read the manufacturer's heat-safety and care guidance."),
        ],
        "head measurement and adjustability": [
            ("Fit first", "{term}: Size, Adjustability, and Material", "Compare {a}, {b}, and {c}; use the size guide and adjustment range before choosing."),
            ("Seasonal use", "Choosing {term} for Your Weather and Routine", "Review {b}, {c}, and {e} for the conditions and activity you have in mind."),
            ("Care check", "{term}: Materials, Fit, and Care", "Check {a}, {c}, and {d}; follow the care instructions for the exact material."),
        ],
        "metal type and material details": [
            ("Material check", "{term}: Metal, Material, and Finish Details", "Compare {a}, {b}, and {c}; verify the exact metal and finish listed for the item."),
            ("Fit and closure", "Choosing {term}: Length, Size, and Closure", "Review {b}, {c}, and {d}; check measurements and fastening style before ordering."),
            ("Care check", "{term}: Finish, Wear, and Everyday Care", "Compare {a}, {d}, and {e}; follow the seller's care instructions for the exact material."),
        ],
        "fabric blend and material feel": [
            ("Fabric check", "{term}: Fabric, Cushioning, and Fit", "Compare {a}, {b}, and {c}; check the material blend and size chart for the exact pair."),
            ("Comfort details", "What to Compare When Choosing {term}", "Review {b}, {c}, and {d}; look for the construction details that match your daily use."),
            ("Care and value", "{term}: Pack Size, Care, and Cost per Pair", "Compare {a}, {d}, and {e}; check washing instructions and the number of pairs included."),
        ],
        "exact filter and appliance compatibility": [
            ("Compatibility first", "{term}: Match the Filter to Your Exact Model", "Check {a}, then compare {b} and {c}; verify the model number before ordering."),
            ("Replacement cost", "{term}: Filter Life and Replacement Cost to Check", "Compare {c}, {d}, and {e}; use the manufacturer's replacement schedule for the exact filter."),
            ("Certification check", "What to Verify Before Buying {term}", "Review {b}, {a}, and {d}; distinguish certified reduction claims from general marketing language."),
        ],
        "stated brightness and lighting coverage": [
            ("Lighting fit", "{term}: Brightness, Runtime, and Placement", "Compare {a}, {b}, and {c}; check the stated lighting coverage for the location you want to illuminate."),
            ("Outdoor setup", "What to Check Before Installing {term}", "Review {b}, {c}, and {d}; sunlight and placement affect charging and runtime."),
            ("Maintenance check", "{term}: Battery, Weather Rating, and Care", "Compare {c}, {d}, and {e}; check whether the battery is replaceable."),
        ],
        "material and adhesive type": [
            ("Surface fit", "{term}: Adhesive, Material, and Surface Fit", "Compare {a}, {b}, and {c}; check the application guidance for the surface you plan to use."),
            ("Durability check", "What to Compare Before Choosing {term}", "Review {c}, {d}, and {e}; verify water or weather-resistance claims on the exact listing."),
            ("Removal check", "{term}: Size, Finish, and Removal Details", "Compare {a}, {b}, and {e}; check whether the adhesive is intended to be removable."),
        ],
        "subject and reader level": [
            ("Reader fit", "{term}: Subject, Level, and Format to Compare", "Compare {a}, {b}, and {c}; check the intended reader level and edition before choosing."),
            ("Inside the book", "What to Check Before Buying {term}", "Review {a}, {d}, and {e}; look at the contents and included exercises or materials."),
            ("Format check", "{term}: Compare Editions and Formats", "Compare {b}, {c}, and {d}; verify the edition and format match what you need."),
        ],
        "overall dimensions and available space": [
            ("Measure first", "{term}: Dimensions, Mounting, and Capacity", "Compare {a}, {b}, and {c}; measure the available space before choosing an organizer."),
            ("Mounting check", "What to Verify Before Installing {term}", "Review {a}, {b}, and {d}; check the mounting method against your wall or cabinet."),
            ("Care check", "{term}: Materials, Moisture, and Cleaning", "Compare {c}, {d}, and {e}; consider moisture exposure and regular cleaning."),
        ],
    })
    return specialized.get(first, [
        ("Quick reference", "Before You Choose {term}: 3 Things to Think About", "Save this quick reference for {term}. Compare {a}, {b}, and {c} before deciding."),
        ("Planning checklist", "A Simple {term} Checklist to Save for Later", "Use this {term} checklist: define what matters, compare {a}, and check {b}."),
        ("Questions to ask", "Questions to Ask Yourself About {term}", "Before narrowing down {term}, ask how you will use it, whether {a} matters most, and what trade-offs you can accept."),
        ("Feature comparison", "What to Compare When Shopping for {term}", "Compare {a}, {b}, and {c} when researching {term}. Check the exact details for each option."),
        ("Everyday use", "How to Choose {term} for Everyday Use", "Start with your everyday needs. For {term}, consider {a}, {c}, and {d} before you settle on an option."),
        ("Common mistakes", "Common {term} Buying Mistakes to Avoid", "Avoid rushing your {term} decision. Check {a}, read the care or use details, and compare the total value."),
        ("Important features", "Which {term} Features Matter Most?", "The most useful {term} features depend on your needs. Start by comparing {a}, {b}, and {d}."),
        ("Comparison guide", "A Quick Guide to Comparing {term}", "Use this quick {term} comparison guide to review {a}, {b}, and {c}."),
        ("Before buying", "What to Know Before You Buy {term}", "Before buying {term}, check {a}, {b}, and {e}. Confirm exact specifications before choosing."),
        ("Details to check", "The {term} Details Worth Checking First", "A better {term} decision starts with the details. Review {a}, {c}, and {e}."),
        ("Narrow options", "How to Narrow Down Your {term} Options", "Make a shortlist for {term}, then compare {b}, {c}, and {d}."),
        ("Practical guide", "A Practical Guide to Finding the Right {term}", "Use your own needs as the guide. For {term}, compare {a}, {d}, and {e}."),
    ])


def build_daily_topic_pin_drafts(topic: str, related_searches: list[str] | None = None,
                                 max_drafts: int = 3, production_date: str | None = None,
                                 exclude_titles: set[str] | None = None,
                                 feedback: list[dict] | None = None,
                                 exclude_creative_angles: set[str] | None = None) -> list[dict]:
    """Create fresh daily informational Pins from Pinterest related searches."""
    from datetime import date
    # Validate the raw query before clean_topic removes source or geography
    # suffixes. A noisy query must not become an apparently valid market just
    # because its bad context was stripped for display.
    if not is_usable_market_term(topic):
        return []
    clean_main = clean_topic(topic)
    if not is_usable_market_term(clean_main):
        return []
    terms = []
    for value in (related_searches or []):
        if not is_usable_market_term(str(value)):
            continue
        term = clean_topic(str(value))
        if term and is_usable_market_term(term) and term.casefold() not in {item.casefold() for item in terms}:
            terms.append(term)
        if len(terms) >= 8:
            break
    if clean_main.casefold() not in {item.casefold() for item in terms}:
        terms.append(clean_main)
    pool = []
    board = board_for_topic(clean_main)
    for term in terms:
        checks = category_checks(term)
        values = list(checks) + list(checks[:1])
        term_templates = daily_title_templates(checks)
        for angle, title_template, description_template in term_templates:
            title = title_template.format(term=term)
            description = description_template.format(
                term=term, a=values[0], b=values[1], c=values[2], d=values[3], e=values[4]
            )
            if term.casefold() not in description.casefold():
                description = f"For {term}, {description[0].lower() + description[1:] if description else ''}"
            pool.append({
                "title": title[:100], "description": description[:500],
                "creative_angle": f"{angle} — {term}",
                "pin_type": "informational", "status": "draft", "destination_url": None,
                "keywords": list(dict.fromkeys([clean_main, term, "tips", "shopping guide"])),
                "agent_generated": True, "board_name": board, "opportunity_id": None,
            })
    if not pool:
        return []

    feedback_rows = [row for row in (feedback or []) if isinstance(row, dict)]
    categories = {str(row.get("reason_category") or "").strip() for row in feedback_rows}
    if "Wrong product or topic" in categories:
        # Keep the core market, but stop expanding into related subtopics that
        # the owner has already flagged as off-target.
        pool = [
            row for row in pool
            if row["creative_angle"].split(" — ", 1)[-1].casefold() == clean_main.casefold()
        ]
    if not pool:
        return []
    rejected_titles = [
        str(row.get("opportunity_title_snapshot") or "").strip().casefold()
        for row in feedback_rows
        if str(row.get("reason_category") or "").strip() == "Duplicate or too similar to another Pin"
        and str(row.get("opportunity_title_snapshot") or "").strip()
    ]

    # Use the owner's rejection patterns to alter future copy rather than
    # merely storing feedback for a report.
    if "Text is hard to read or poorly arranged" in categories:
        for row in pool:
            description = row["description"]
            if len(description) > 175:
                row["description"] = description[:172].rsplit(" ", 1)[0] + "…"
    if "Facts or claims are not trustworthy" in categories:
        for row in pool:
            row["description"] = (
                row["description"].rstrip()
                + " Verify exact specifications and seller details before choosing."
            )[:500]
    if "Duplicate or too similar to another Pin" in categories and rejected_titles:
        pool = [
            row for row in pool
            if all(
                SequenceMatcher(None, row["title"].casefold(), rejected).ratio() < 0.80
                for rejected in rejected_titles
            )
        ]
    preferred_angles = []
    if "Title or description is weak" in categories:
        preferred_angles = ["Feature comparison", "Quick reference", "Details to check", "Narrow options"]
    elif "Not useful or compelling for Pinterest" in categories:
        preferred_angles = ["Quick reference", "Feature comparison", "Details to check", "Everyday use"]
    if preferred_angles:
        priority = {angle: index for index, angle in enumerate(preferred_angles)}
        pool.sort(key=lambda row: priority.get(row["creative_angle"].split(" — ", 1)[0], len(priority)))

    try:
        target = max(1, min(10, int(max_drafts)))
    except (TypeError, ValueError):
        target = 3
    try:
        day_number = date.fromisoformat(str(production_date)).toordinal() if production_date else date.today().toordinal()
    except ValueError:
        day_number = date.today().toordinal()
    start = 0 if preferred_angles else (day_number * target) % len(pool)
    excluded = {str(value).strip().casefold() for value in (exclude_titles or set())}
    excluded_angles = {
        str(value).strip().casefold() for value in (exclude_creative_angles or set())
    }
    selected = []
    selected_terms: set[str] = set()

    # First pass: spread the batch across distinct related-search terms.
    # Only create a second creative for a term after every usable term has had
    # a chance to receive one Pin.
    for offset in range(len(pool)):
        row = pool[(start + offset) % len(pool)]
        term_key = row["creative_angle"].rsplit(" — ", 1)[-1].casefold()
        if (
            term_key in selected_terms
            or row["title"].casefold() in excluded
            or row["creative_angle"].casefold() in excluded_angles
        ):
            continue
        if not is_usable_daily_pin_draft(row):
            continue
        selected.append(row)
        selected_terms.add(term_key)
        excluded.add(row["title"].casefold())
        excluded_angles.add(row["creative_angle"].casefold())
        if len(selected) >= target:
            return selected

    # If the caller explicitly requests more Pins than there are distinct
    # related-search terms, fill the remainder with different angles.
    for offset in range(len(pool)):
        row = pool[(start + offset) % len(pool)]
        if (
            row["title"].casefold() in excluded
            or row["creative_angle"].casefold() in excluded_angles
            or not is_usable_daily_pin_draft(row)
        ):
            continue
        selected.append(row)
        excluded.add(row["title"].casefold())
        excluded_angles.add(row["creative_angle"].casefold())
        if len(selected) >= target:
            break
    return selected
