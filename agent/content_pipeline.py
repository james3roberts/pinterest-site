"""Source-honest, category-aware Pin copy for the free JRC content pipeline.
Drafts are shopping guides, not claims about an individual listing.
"""
from __future__ import annotations
import re
from board_strategy import board_for_topic

CATEGORY_CHECKS = {
    "bags": ("capacity and dimensions", "compartment layout", "materials and insulation", "cleaning and care", "carrying comfort"),
    "footwear": ("fit and available widths", "cushioning and support", "traction for the intended surface", "materials and breathability", "care and expected use"),
    "pets": ("pet size and sleeping style", "support and shape", "cover removal and cleaning", "materials and durability", "available sizes"),
    "beauty": ("skin or hair type suitability", "ingredient and material lists", "fragrance and sensitivity preferences", "routine compatibility", "package size and cost per use"),
    "kitchen": ("capacity and dimensions", "controls and ease of use", "cleanup requirements", "counter or storage space", "included accessories and warranty"),
    "tools": ("intended task and workload", "power source and compatibility", "weight and ergonomics", "included accessories", "warranty and replacement parts"),
    "tech": ("device compatibility", "connectivity and setup", "battery or power needs", "comfort and everyday use", "warranty and support"),
    "home": ("dimensions and available space", "materials and construction", "installation or setup", "cleaning and maintenance", "storage and everyday use"),
    "gifts": ("recipient interests", "how it will be used", "personalization options", "budget and value", "shipping and return timing"),
    "general": ("fit for your needs", "materials and construction", "useful features", "care and maintenance", "total cost and warranty"),
}

def clean_topic(value: str) -> str:
    """Turn a search phrase into a readable topic without adding product claims."""
    topic = re.sub(r"\s+", " ", str(value or "")).strip(" -:|")
    topic = re.sub(r"^(?:best|top|cheap|affordable)\s+", "", topic, flags=re.I)
    topic = re.sub(r"\s+(?:reviews?|buying guide|comparison)$", "", topic, flags=re.I)
    return topic[:70].strip() or "Products Worth Comparing"

def category_checks(topic: str) -> tuple[str, ...]:
    value = topic.casefold()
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
    """Build up to five distinct, source-honest shopping Pins for a topic.

    These are linked-content candidates, not verified product listings. They
    intentionally have no retailer URL until a permitted destination is checked.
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
        "destination_url": None, "keywords": [topic, "buying guide", "product comparison"],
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
    ]
    try:
        limit = max(1, min(len(rows), int(max_drafts)))
    except (TypeError, ValueError):
        limit = 2
    return [{
        "title": title[:100], "description": description[:500],
        "creative_angle": angle, "pin_type": "informational", "status": "draft",
        "destination_url": None, "keywords": [topic, "tips", "checklist", "ideas"],
        "agent_generated": True, "board_name": board_for_topic(topic),
    } for angle, title, description in rows[:limit]]


def build_daily_topic_pin_drafts(topic: str, related_searches: list[str] | None = None,
                                 max_drafts: int = 3, production_date: str | None = None,
                                 exclude_titles: set[str] | None = None) -> list[dict]:
    """Create fresh daily informational Pins from Pinterest related searches."""
    from datetime import date
    clean_main = clean_topic(topic)
    terms = []
    for value in (related_searches or []):
        term = clean_topic(str(value))
        if term and term.casefold() not in {item.casefold() for item in terms}:
            terms.append(term)
        if len(terms) >= 8:
            break
    if clean_main.casefold() not in {item.casefold() for item in terms}:
        terms.append(clean_main)
    templates = [
        ("Quick reference", "Before You Choose {term}: 3 Things to Think About",
         "Save this quick reference for {term}. Compare {a}, {b}, and {c} before deciding."),
        ("Planning checklist", "A Simple {term} Checklist to Save for Later",
         "Use this {term} checklist: define what matters, compare {a}, and check {b}. Save it for your next research session."),
        ("Questions to ask", "Questions to Ask Yourself About {term}",
         "Before narrowing down {term}, ask how you will use it, whether {a} matters most, and what trade-offs you can accept."),
        ("Feature comparison", "What to Compare When Shopping for {term}",
         "Compare {a}, {b}, and {c} when researching {term}. Check the exact details for each option rather than relying on generic rankings."),
        ("Everyday use", "How to Choose {term} for Everyday Use",
         "Start with your everyday needs. For {term}, consider {a}, {c}, and {d} before you settle on an option."),
        ("Common mistakes", "Common {term} Buying Mistakes to Avoid",
         "Avoid rushing your {term} decision. Check {a}, read the care or use details, and compare the total value before choosing."),
        ("Important features", "Which {term} Features Matter Most?",
         "The most useful {term} features depend on your needs. Start by comparing {a}, {b}, and {d}; then check the details on each listing."),
        ("Comparison guide", "A Quick Guide to Comparing {term}",
         "Use this quick {term} comparison guide to review {a}, {b}, and {c}. Keep your priorities consistent across every option."),
        ("Before buying", "What to Know Before You Buy {term}",
         "Before buying {term}, check {a}, {b}, and {e}. Confirm measurements, specifications, and seller policies on the live listing."),
        ("Details to check", "The {term} Details Worth Checking First",
         "A better {term} decision starts with the details. Review {a}, {c}, and {e} before comparing prices."),
        ("Narrow options", "How to Narrow Down Your {term} Options",
         "Make a shortlist for {term} by deciding which features matter, then compare {b}, {c}, and {d} across your options."),
        ("Practical guide", "A Practical Guide to Finding the Right {term}",
         "Use your own needs as the guide. For {term}, compare {a}, {d}, and {e}, and verify the exact details before choosing."),
    ]
    pool = []
    board = board_for_topic(clean_main)
    for term in terms:
        checks = category_checks(term)
        values = list(checks) + list(checks[:1])
        for angle, title_template, description_template in templates:
            title = title_template.format(term=term)
            description = description_template.format(
                term=term, a=values[0], b=values[1], c=values[2], d=values[3], e=values[4]
            )
            pool.append({
                "title": title[:100], "description": description[:500],
                "creative_angle": f"{angle} — {term}",
                "pin_type": "informational", "status": "draft", "destination_url": None,
                "keywords": list(dict.fromkeys([clean_main, term, "tips", "shopping guide"])),
                "agent_generated": True, "board_name": board, "opportunity_id": None,
            })
    if not pool:
        return []
    try:
        target = max(1, min(5, int(max_drafts)))
    except (TypeError, ValueError):
        target = 3
    try:
        day_number = date.fromisoformat(str(production_date)).toordinal() if production_date else date.today().toordinal()
    except ValueError:
        day_number = date.today().toordinal()
    start = (day_number * target) % len(pool)
    excluded = {str(value).strip().casefold() for value in (exclude_titles or set())}
    selected = []
    for offset in range(len(pool)):
        row = pool[(start + offset) % len(pool)]
        if row["title"].casefold() in excluded:
            continue
        selected.append(row)
        excluded.add(row["title"].casefold())
        if len(selected) >= target:
            break
    return selected
