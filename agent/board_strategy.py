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
    "Pet Toys & Enrichment": "Pet toys, enrichment products, and activity accessories for dogs and cats.",
    "Dog Walking & Leashes": "Dog leashes, harnesses, walking accessories, and practical outdoor gear for everyday pet walks.",
    "Cat Litter & Hygiene": "Cat litter, litter boxes, liners, and practical products for everyday cat care.",
    "Aquarium & Fish Tank Essentials": "Aquarium equipment, fish tank supplies, filtration, and accessories for aquatic pets.",
    "Bird Care & Accessories": "Bird cages, feeders, toys, and practical supplies for pet bird care.",
    "Pet Essentials": "Useful pet products and everyday care accessories across dogs, cats, and other household pets.",
    "Camping & Outdoor Essentials": "Camping equipment and practical outdoor products for trips, campsites, and overnight use.",
    "Hiking & Trail Gear": "Hiking and trail accessories, with practical comparisons of fit, durability, and outdoor use.",
    "Fishing Gear & Tackle": "Fishing equipment, tackle, and accessories for different fishing styles and conditions.",
    "Cycling Accessories": "Cycling gear and bicycle accessories for commuting, road riding, and recreation.",
    "Pickleball Gear & Accessories": "Pickleball paddles, balls, bags, and accessories for practice and play.",
    "Golf Gear & Accessories": "Golf equipment and accessories for practice, play, and course use.",
    "Soccer Gear & Accessories": "Soccer balls, training gear, and accessories for players and teams.",
    "Insulated Lunch Bags & Coolers": "Insulated lunch bags, food carriers, and compact coolers for work, school, travel, and everyday use.",
    "Walking Shoes & Comfort Footwear": "Walking shoes and comfort footwear, with practical comparisons of fit, cushioning, traction, and everyday support.",
    "Winter Gloves & Cold-Weather Gear": "Winter gloves and cold-weather accessories for work, commuting, outdoor activities, and everyday use.",
    "Kitchen & Meal Prep Essentials": "Useful kitchen tools, meal-prep gear, and everyday appliances with practical buying comparisons.",
    "Travel Organizers & Accessories": "Travel organizers and compact accessories that help keep luggage, toiletries, and everyday travel items organized.",
    "Everyday Tech & Accessories": "Useful everyday technology and accessories, with compatibility, setup, comfort, and value in mind.",
    "Beauty & Personal Care Finds": "Beauty and personal-care products, with practical comparisons of ingredients, materials, routine fit, and value.",
    "Outdoor & Fitness Gear": "Outdoor and fitness gear for hiking, camping, exercise, and active everyday use.",
    "Baby & Kids Essentials": "Baby gear, kids products, toys, and practical family essentials, with age and use-case details checked carefully.",
    "Office & School Essentials": "Office equipment, school supplies, desk accessories, and practical tools for study and work.",
    "Automotive & Car Accessories": "Useful car, vehicle, and mobility accessories with fitment and compatibility checked before choosing.",
    "Books & Learning Finds": "Books, learning tools, study aids, and educational products for different interests and age groups.",
    "Music & Instruments": "Musical instruments, recording accessories, and audio equipment for practice and creative work.",
    "Crafts & Hobby Supplies": "Craft materials, hobby equipment, sewing, art, and creative supplies for hands-on projects.",
    "Sports & Recreation Gear": "Sports equipment and recreation accessories for fitness, team sports, cycling, and outdoor activities.",
    "Garden & Outdoor Living": "Garden tools, patio products, lawn care, and outdoor living essentials.",
    "Home Cleaning & Laundry": "Cleaning tools, laundry equipment, and practical household maintenance products.",
    "Food & Drink Accessories": "Coffee, drinkware, food storage, and practical accessories for everyday meals and beverages.",
    "Fashion & Everyday Accessories": "Wallets, eyewear, headwear, keychains, and useful everyday accessories with practical fit and material comparisons.",
    "Everyday Finds": "Practical product discoveries for useful products that do not yet fit one of JRC's established market boards.",
}

BOARD_ALIASES = {
    "Construction Gear That Works": ("construction gear", "work gear", "workwear", "tools for work", "work tools", "work essentials", "work gloves"),
    "Small Space Home Organization": ("small space organization", "small space home organization", "home organization", "small home storage", "closet organization", "compact storage"),
    "Affordable Home Upgrades & Decor": ("affordable home decor", "budget home upgrades", "home upgrades", "home decor", "affordable decor"),
    "Gift Ideas for Women": ("gifts for women", "gift ideas for her", "gifts for her", "women gift ideas", "womens gifts", "womens gift ideas", "gift ideas women"),
    "Gift Ideas for Men": ("gifts for men", "gift ideas for him", "gifts for him", "men gift ideas", "mens gifts", "mens gift ideas", "gift ideas men"),
    "Gift Ideas for Kids": ("gifts for kids", "gift ideas for children", "kids gift ideas", "childrens gifts", "kids presents"),
    "Gift Ideas": ("gift inspiration", "gift ideas"),
    "Dog Beds & Pet Comfort": ("dog beds", "pet beds", "cat beds", "pet comfort"),
    "Pet Toys & Enrichment": ("pet toys", "dog toys", "cat toys", "pet enrichment"),
    "Dog Walking & Leashes": ("dog leashes", "dog harnesses", "dog walking gear"),
    "Cat Litter & Hygiene": ("cat litter", "litter boxes", "cat hygiene"),
    "Aquarium & Fish Tank Essentials": ("aquarium accessories", "fish tank supplies", "aquarium equipment"),
    "Bird Care & Accessories": ("bird supplies", "bird care", "bird accessories"),
    "Pet Essentials": ("pet essentials", "pet products", "pet supplies", "dog and cat essentials"),
    "Insulated Lunch Bags & Coolers": ("lunch bags", "cooler bags", "food carriers"),
    "Walking Shoes & Comfort Footwear": ("walking shoes", "comfort shoes", "everyday footwear"),
    "Winter Gloves & Cold-Weather Gear": ("winter gloves", "cold weather gear", "cold-weather accessories"),
    "Kitchen & Meal Prep Essentials": ("kitchen finds", "kitchen products", "kitchen essentials", "kitchen gadgets", "meal prep"),
    "Travel Organizers & Accessories": ("travel organizers", "travel accessories", "travel organization"),
    "Everyday Tech & Accessories": ("tech gadgets", "everyday tech", "technology finds"),
    "Beauty & Personal Care Finds": ("beauty products", "self care", "beauty and skincare"),
    "Outdoor & Fitness Gear": ("outdoor gear", "fitness essentials"),
    "Camping & Outdoor Essentials": ("camping gear", "camping equipment"),
    "Hiking & Trail Gear": ("hiking gear", "trail gear"),
    "Fishing Gear & Tackle": ("fishing gear", "fishing tackle"),
    "Cycling Accessories": ("cycling accessories", "bicycle accessories"),
    "Pickleball Gear & Accessories": ("pickleball gear", "pickleball accessories"),
    "Golf Gear & Accessories": ("golf gear", "golf accessories"),
    "Soccer Gear & Accessories": ("soccer gear", "soccer equipment"),
    "Baby & Kids Essentials": ("baby gear", "baby products", "kids products", "children's products", "toddler essentials", "toys"),
    "Office & School Essentials": ("office supplies", "school supplies", "desk accessories", "study supplies", "work from home equipment"),
    "Automotive & Car Accessories": ("car accessories", "auto accessories", "vehicle accessories", "automotive products", "car gadgets"),
    "Books & Learning Finds": ("books", "learning tools", "study aids", "educational products"),
    "Music & Instruments": ("musical instruments", "guitar accessories", "music gear", "recording equipment"),
    "Crafts & Hobby Supplies": ("craft supplies", "hobby supplies", "sewing supplies", "art supplies", "crochet supplies"),
    "Sports & Recreation Gear": ("sports equipment", "fitness gear", "recreation equipment", "cycling accessories", "team sports gear"),
    "Garden & Outdoor Living": ("garden tools", "patio products", "lawn care", "outdoor living"),
    "Home Cleaning & Laundry": ("cleaning supplies", "laundry products", "vacuum cleaners", "household cleaning"),
    "Food & Drink Accessories": ("coffee accessories", "drinkware", "food storage", "water bottles", "tumblers"),
    "Fashion & Everyday Accessories": ("wallets", "card cases", "eyewear", "sunglasses", "headwear", "keychains", "everyday accessories"),
    "Everyday Finds": ("product guides", "product discoveries", "everyday finds"),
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

    With no live account inventory, only the three owner-confirmed boards are
    treated as existing. Other topics map to stable board proposals rather than
    being assumed to exist or creating one board per search phrase. Supplying
    inventory lets reports verify actual account boards.
    """
    value = re.sub(r"\s+", " ", str(topic or "")).casefold()
    # Resolve specific product phrases before broad keywords such as
    # "construction" and "storage" can capture unrelated products.
    if re.search(r"\b(?:construction paper|printer paper|copy paper|notebook paper|cardstock|printer labels)\b", value):
        target = "Office & School Essentials"
        rationale = "Paper and printing supplies belong with office and school products, not construction tools."
    elif re.search(r"\b(?:food storage|food containers?|meal prep containers?|lunch containers?)\b", value):
        target = "Food & Drink Accessories"
        rationale = "Food-storage products serve meal, kitchen, and food-carrying use cases."
    elif re.search(r"\b(?:travel|luggage|jewelry organizers?|jewellery organizers?|toiletry|packing cube)\b", value):
        target = "Travel Organizers & Accessories"
        rationale = "Travel-specific organizers belong with travel accessories rather than general fashion or home storage."
    elif re.search(r"\b(?:wallets?|card cases?|card holders?|glasses|sunglasses|eyewear|headwear|hats?|beanies|keychains?|key rings?)\b", value):
        target = "Fashion & Everyday Accessories"
        rationale = "Small fashion and everyday-carry accessories are grouped together instead of creating a board for each product phrase."
    elif re.search(r"\b(?:home fragrance|candles?|wax melts)\b", value):
        target = "Affordable Home Upgrades & Decor"
        rationale = "Home fragrance and candles are relevant home-lifestyle and decor content."
    elif re.search(r"\b(?:hair tools?|curling irons?|hair dryers?|straighteners?|styling brushes?)\b", value):
        target = "Beauty & Personal Care Finds"
        rationale = "Hair styling tools belong with beauty and personal-care products."
    elif re.search(r"\b(?:bags and luggage|luggage|suitcases?|duffel bags?|tote bags?|backpacks?|rucksacks?)\b", value):
        target = "Travel Organizers & Accessories"
        rationale = "Bags and luggage are grouped with travel accessories rather than assigned a new board per bag type."
    elif re.search(r"\b(?:jewelry|jewellery|charms?|pendants?|watches?)\b", value):
        target = "Fashion & Everyday Accessories"
        rationale = "Jewelry and small accessories share one stable fashion board."
    elif re.search(r"\b(?:coffee cups?|tea cups?|mugs?|drinkware)\b", value):
        target = "Food & Drink Accessories"
        rationale = "Cups and drinkware are grouped with everyday food and beverage accessories."
    elif re.search(r"\b(?:gift|gifts|present|stocking stuffer)\b", value):
        if re.search(r"\b(?:women|woman|mom|mother|wife|her)\b", value):
            target = "Gift Ideas for Women"
        elif re.search(r"\b(?:men|man|dad|father|husband|him)\b", value):
            target = "Gift Ideas for Men"
        elif re.search(r"\b(?:kids|children|child|teen)\b", value):
            target = "Gift Ideas for Kids"
        else:
            target = "Gift Ideas"
        rationale = "The opportunity is explicitly gift-led; keep gift audiences together on a relevant board."
    elif re.search(r"\b(?:car phone mounts?|car chargers?|car seat covers?|trunk organizers?|car trunk organizers?|car organizers?|vehicle storage|dashcams?|dash cams?|floor mats?|car mats?|car bike racks?|motorcycle accessories|auto accessories)\b", value):
        target = "Automotive & Car Accessories"
        rationale = "Vehicle-specific accessories should stay together even when their names include storage or organization terms."
    elif re.search(r"\b(?:packing cubes?|luggage organizers?|travel toiletry bags?|travel organizers?|suitcase organizers?|passport holders?|travel accessories)\b", value):
        target = "Travel Organizers & Accessories"
        rationale = "Travel-specific organizers belong with travel accessories rather than general home storage."
    elif re.search(r"\b(?:cycling accessories|bicycle accessories|bike accessories|cycling gear|bike storage|bicycle storage|bike racks?|bicycle racks?|bike lights?|bicycle lights?|bike helmets?|bicycle helmets?)\b", value):
        target = "Cycling Accessories"
        rationale = "Bicycle-specific accessories form a distinct activity market."
    elif re.search(r"\b(?:work glove|work gloves|workwear|construction|jobsite|drill|saw|safety vest|toolbox|hand tools?|power tools?|cordless tools?|impact driver)\b", value):
        target = "Construction Gear That Works"
        rationale = "This directly matches the existing construction and work-gear board."
    elif re.search(r"\b(?:small space|closet|pantry|storage|organization|organizing|shelf|space saving)\b", value):
        target = "Small Space Home Organization"
        rationale = "This directly matches the existing small-space organization board."
    elif re.search(r"\b(?:trash bags?|paper towels?|tissues?|toilet paper|sponges?|scrubbers?|dish soap|household consumables)\b", value):
        target = "Home Cleaning & Laundry"
        rationale = "Everyday household consumables belong with cleaning and replenishment essentials."
    elif re.search(r"\b(?:home upgrade|home decor|decor|room makeover|renter friendly|lighting|bedding|furniture)\b", value):
        target = "Affordable Home Upgrades & Decor"
        rationale = "This directly matches the existing affordable home-upgrades and decor board."
    elif re.search(r"\b(?:dog bed|dog beds|cat bed|cat beds|pet bed|pet beds)\b", value):
        target = "Dog Beds & Pet Comfort"
        rationale = "Pet beds and comfort products are a focused product market with specific sizing and care considerations."
    elif re.search(r"\b(?:pet toy|pet toys|dog toy|dog toys|cat toy|cat toys|enrichment)\b", value):
        target = "Pet Toys & Enrichment"
        rationale = "Pet toys and enrichment products serve a distinct play and activity use case."
    elif re.search(r"\b(?:dog leash|dog leashes|dog harness|dog harnesses|dog walking)\b", value):
        target = "Dog Walking & Leashes"
        rationale = "Leashes and walking accessories are a focused dog-outdoor market."
    elif re.search(r"\b(?:cat litter|litter box|litter boxes|cat hygiene)\b", value):
        target = "Cat Litter & Hygiene"
        rationale = "Cat litter and hygiene products form a distinct recurring household market."
    elif re.search(r"\b(?:aquarium|fish tank|fish tanks)\b", value):
        target = "Aquarium & Fish Tank Essentials"
        rationale = "Aquarium products have specialized equipment and compatibility requirements."
    elif re.search(r"\b(?:bird supplies|bird care|bird cage|bird feeder)\b", value):
        target = "Bird Care & Accessories"
        rationale = "Bird care products serve a distinct pet audience and equipment use case."
    elif re.search(r"\b(?:dog|puppy|pet|cat|kitten)\b", value):
        target = "Pet Essentials"
        rationale = "General pet products deserve a relevant board without being mixed into unrelated markets."
    elif re.search(r"\b(?:baby|babies|stroller|car seat|carseat|diaper|crib|toddler|child|children|kids|toy|toys|high chair)\b", value):
        target = "Baby & Kids Essentials"
        rationale = "Baby and children's products have distinct age, fit, and use-case considerations."
    elif re.search(r"\b(?:office|school|stationery|notebook|printer paper|copy paper|construction paper|pencil|calculator|desk supplies)\b", value):
        target = "Office & School Essentials"
        rationale = "Office and school products serve a focused work and study audience."
    elif re.search(r"\b(?:automotive|auto|vehicle|car|dashcam|tire|tyre|motorcycle|scooter|ebike|car accessory)\b", value):
        target = "Automotive & Car Accessories"
        rationale = "Vehicle accessories are a distinct market where fitment and compatibility matter."
    elif re.search(r"\b(?:book|books|textbook|workbook|flashcards|learning|study aid|educational)\b", value):
        target = "Books & Learning Finds"
        rationale = "Books and learning products serve a distinct education and information market."
    elif re.search(r"\b(?:guitar|piano|drum|microphone|amplifier|instrument|ukulele|violin|music gear|recording)\b", value):
        target = "Music & Instruments"
        rationale = "Musical instruments and recording accessories are a distinct hobby and equipment market."
    elif re.search(r"\b(?:craft|hobby|sewing|crochet|knitting|beads|resin|scrapbook|embroidery|cricut|art supplies|stickers?)\b", value):
        target = "Crafts & Hobby Supplies"
        rationale = "Craft and hobby products serve a distinct creative-project audience."
    elif re.search(r"\b(?:winter glove|winter gloves|cold weather|thermal glove|heated glove)\b", value):
        target = "Winter Gloves & Cold-Weather Gear"
        rationale = "Cold-weather gloves are a specific seasonal product market separate from construction gear."
    elif re.search(r"\b(?:camping|tent|sleeping bag|camp stove)\b", value):
        target = "Camping & Outdoor Essentials"
        rationale = "Camping products serve a distinct trip and overnight-use market."
    elif re.search(r"\b(?:hiking|trail|trekking)\b", value):
        target = "Hiking & Trail Gear"
        rationale = "Hiking and trail products have specialized fit, durability, and outdoor-use needs."
    elif re.search(r"\b(?:fishing|tackle|fishing rod)\b", value):
        target = "Fishing Gear & Tackle"
        rationale = "Fishing gear and tackle serve a distinct activity-specific market."
    elif re.search(r"\b(?:cycling|bicycle|bike accessories)\b", value):
        target = "Cycling Accessories"
        rationale = "Cycling accessories serve a distinct bicycle-use audience."
    elif re.search(r"\b(?:pickleball)\b", value):
        target = "Pickleball Gear & Accessories"
        rationale = "Pickleball gear serves a distinct sport and buyer audience."
    elif re.search(r"\b(?:golf)\b", value):
        target = "Golf Gear & Accessories"
        rationale = "Golf equipment and accessories form a distinct sports market."
    elif re.search(r"\b(?:soccer)\b", value):
        target = "Soccer Gear & Accessories"
        rationale = "Soccer gear and training accessories serve a focused sport audience."
    elif re.search(r"\b(?:sports|basketball|football|baseball|tennis|hunting|kayak|fitness|exercise|workout|gym)\b", value):
        target = "Sports & Recreation Gear"
        rationale = "Sports and recreation products have distinct activity-specific requirements."
    elif re.search(r"\b(?:garden|gardening|lawn|patio|grill|mower|planter|greenhouse|solar lights?)\b", value):
        target = "Garden & Outdoor Living"
        rationale = "Garden and outdoor-living products form a separate home and recreation market."
    elif re.search(r"\b(?:cleaning|vacuum|mop|detergent|broom|washer|dryer|laundry|steamer|iron|trash bin|trash bags?|paper towels?|tissues?|toilet paper|sponges?|scrubbers?|dish soap|household consumables)\b", value):
        target = "Home Cleaning & Laundry"
        rationale = "Cleaning and laundry products are a focused household-maintenance market."
    elif re.search(r"\b(?:tea|water bottle|water filters?|tumbler|thermos|drinkware|food storage|paper plates?|paper napkins?|disposable tableware|coffee filters?)\b", value):
        target = "Food & Drink Accessories"
        rationale = "Drinkware and food-storage accessories are a distinct everyday-use market."
    elif re.search(r"\b(?:lunch bag|lunch bags|cooler bag|cooler bags|food carrier)\b", value):
        target = "Insulated Lunch Bags & Coolers"
        rationale = "Lunch carriers and compact coolers are a focused product market, not general kitchen content."
    elif re.search(r"\b(?:walking shoe|walking shoes|shoe|shoes|boot|boots|sneaker|sneakers|footwear|sock|socks)\b", value):
        target = "Walking Shoes & Comfort Footwear"
        rationale = "Footwear is a distinct buying category; do not bury it in a generic style board."
    elif re.search(r"\b(?:kitchen|cookware|blender|air fryer|coffee maker|food storage|meal prep|mixer)\b", value):
        target = "Kitchen & Meal Prep Essentials"
        rationale = "The topic is a kitchen or meal-preparation product market."
    elif re.search(r"\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\b", value):
        target = "Everyday Tech & Accessories"
        rationale = "The topic is an everyday technology or accessory market."
    elif re.search(r"\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care|deodorant|toothpaste|toothbrush|razors?|shaving|floss|mouthwash|soap|body wash|hygiene|toiletries|hairbrush|comb|cotton swabs|wipes)\b", value):
        target = "Beauty & Personal Care Finds"
        rationale = "The topic is a beauty or personal-care market."
    elif re.search(r"\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\b", value):
        target = "Outdoor & Fitness Gear"
        rationale = "The topic serves an outdoor or fitness shopping audience."
    else:
        target = "Everyday Finds"
        rationale = "No established board is a clear fit; hold the topic in one stable catch-all board instead of creating a separate board for every search phrase."

    known = list(KNOWN_EXISTING_BOARDS if existing_boards is None else existing_boards)
    known_normalized = {normalize_board_name(name) for name in known}
    target_aliases = board_match_names(target)
    matched = next((name for name in known if normalize_board_name(name) in target_aliases), None)
    exists = bool(matched)
    description = BOARD_DESCRIPTIONS.get(target) or (
        f"Focused product discoveries and practical comparisons for {str(topic or target).strip()}. "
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
        f"Focused product discoveries and practical comparisons for {board_name}. "
        "Review fit, features, materials, and current seller details before choosing.",
    )
