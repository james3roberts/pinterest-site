"""Free query-discovery sources for JRC Market Hunter.

Google Trends captures current spikes. Google autocomplete can expose longer,
product-oriented query formulations, but suggestions are NOT search-volume data
or proof of purchase intent. Keep this source labelled accordingly.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor


# A deliberately broad seed set. These are discovery prompts, not findings.
SEED_QUERIES = (
    # Broad consumer-market coverage. These are discovery prompts, not findings.
    "best home products", "best home organization products", "best small kitchen appliances",
    "best kitchen gadgets", "best bedding and pillows", "best bathroom organizers",
    "best cleaning tools", "best lighting for home", "best furniture for small spaces",
    "best patio and garden products", "best lawn and garden tools",
    "best pet products", "best dog products", "best dog beds", "best cat products", "best pet accessories",
    "best baby products", "best baby gear", "best kids toys", "best educational toys",
    "best gifts for women", "best gifts for men", "best gifts for kids", "best gifts for couples",
    "best clothing and fashion accessories", "best handbags and purses", "best shoes and boots",
    "best jewelry and watches", "best beauty products", "best skincare products",
    "best hair care tools", "best personal care products",
    "best technology products", "best consumer electronics", "best smart home devices", "best gaming accessories",
    "best computer accessories", "best phone accessories", "best headphones and earbuds",
    "best cameras and photography gear", "best home office equipment", "best office supplies",
    "best school supplies", "best backpacks and bags", "best travel luggage",
    "best travel accessories", "best car accessories", "best automotive tools",
    "best fitness equipment", "best exercise accessories", "best outdoor recreation gear",
    "best camping equipment", "best hiking gear", "best sports equipment",
    "best cycling accessories", "best hobby and craft supplies", "best art supplies",
    "best musical instruments and accessories", "best books and learning products",
    "best kitchen storage containers", "best food storage products", "best coffee equipment",
    "best cookware", "best cordless tools", "best hand tools", "best workwear",
    "best winter gloves", "best walking shoes",
    # Buyer-problem and product-subtype searches surface narrower markets.
    "best walking shoes for standing all day", "best wide width walking shoes",
    "best waterproof walking shoes", "best orthopedic dog beds for large dogs",
    "best washable dog beds", "best cooling dog beds",
    "best crossbody handbags for travel", "best cordless drill for homeowners",
    "best wireless earbuds for small ears", "best compact air fryer for small kitchens",
    "best backpack for commuting", "best winter work gloves",
    # Small-ticket and everyday accessory markets are intentionally included.
    "best stickers", "best keychains", "best phone grips", "best charging cables",
    "best cable organizers", "best pens and pencils", "best reusable water bottles",
    "best storage labels", "best party supplies", "best seasonal decorations",
    "best hair accessories", "best kitchen towels", "best socks",
    "best travel toiletry bags", "best pet toys", "best cat litter boxes",
    "best aquarium accessories", "best fish tank supplies", "best dog leashes",
    "best bird supplies", "best home office accessories", "best craft tools",
    "best jewelry organizers", "best car phone mounts", "best batteries",
    "best solar lights", "best garden seeds", "best plant pots", "best compost bins",
    "best outdoor lights", "best camping accessories", "best kids lunch boxes",
    "best water filters", "best food containers", "best baking accessories",
    "best cooking utensils", "best air fryer accessories", "best ice cube trays",
    "best cleaning brushes", "best microfiber cloths", "best laundry accessories",
    "best shower organizers", "best bath mats", "best blankets", "best curtains",
    "best wall decor", "best budget furniture",
    # Small-ticket purchases and low-friction add-ons are valid markets too.
    "best everyday products under $10", "best useful products under $15",
    "best useful products under $20", "best stocking stuffers under $10",
    "best useful products under $5", "best small gifts under $5",
    "best accessories under $5", "best low cost replacement parts",
    "best inexpensive everyday essentials", "best small add-on purchases",
    "best budget household refills", "best inexpensive stationery",
    "best phone and tablet add-ons under $10", "best car interior accessories under $10",
    "best craft and hobby add-ons under $5", "best party favors under $5",
    "best gift ideas under $15", "best gift ideas under $25",
    "best phone accessories under $15", "best desk accessories under $20",
    "best kitchen gadgets under $20", "best pet accessories under $20",
    "best travel accessories under $20", "best car accessories under $20",
    "best garden accessories under $20", "best craft supplies under $15",
    "best reusable household items under $20", "best small home upgrades under $30",
    "best inexpensive replacement parts and accessories",
    "best affordable hobby supplies", "best budget party supplies",
    "best everyday carry accessories", "best small organization products",
    # Everyday replenishment markets: low-cost items people replace regularly.
    "best oral care products", "best toothpaste and toothbrushes",
    "best personal hygiene products", "best toiletries under $15",
    "best deodorants", "best shaving accessories", "best hair brushes and combs",
    "best bathroom essentials", "best shower and bath accessories",
    "best household consumables", "best paper towels and tissues",
    "best trash bags and liners", "best dishwashing supplies",
    "best sponges and scrubbers", "best laundry supplies under $20",
    "best food wraps and storage bags", "best disposable household supplies",
)

OUTLIER_SEED_QUERIES = frozenset({
    "best walking shoes for standing all day",
    "best wide width walking shoes",
    "best waterproof walking shoes",
    "best orthopedic dog beds for large dogs",
    "best washable dog beds",
    "best cooling dog beds",
    "best crossbody handbags for travel",
    "best cordless drill for homeowners",
    "best wireless earbuds for small ears",
    "best compact air fryer for small kitchens",
    "best backpack for commuting",
    "best winter work gloves",
})


def parse_google_approx_traffic(value: object) -> int | None:
    """Parse Google Trends RSS approximate traffic labels such as 20K+."""
    if value is None:
        return None
    normalized = str(value).strip().replace(",", "")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([KMB]?)\s*\+?", normalized, re.I)
    if not match:
        return None
    multiplier = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
    return int(float(match.group(1)) * multiplier[match.group(2).upper()])


def parse_google_suggest(payload: object, seed: str) -> list[str]:
    """Extract unique suggestion strings from Google's Firefox-style JSON."""
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        return []
    suggestions = []
    seen = {seed.casefold()}
    for value in payload[1]:
        if not isinstance(value, str):
            continue
        title = " ".join(value.split()).strip()
        key = title.casefold()
        if title and key not in seen:
            seen.add(key)
            suggestions.append(title)
    return suggestions


def collect_google_suggestions(seeds: tuple[str, ...] = SEED_QUERIES) -> list[dict]:
    """Collect autocomplete expansions concurrently; failures are isolated per seed."""
    def collect_seed(seed: str) -> list[dict]:
        params = urllib.parse.urlencode({
            "client": "firefox",
            "q": seed,
            "hl": "en",
            "gl": "us",
        })
        endpoint = "https://suggestqueries.google.com/complete/search?" + params
        request = urllib.request.Request(
            endpoint,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JRC-Market-Hunter/0.1)"},
        )
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return [{
                "title": suggestion,
                "url": "https://www.google.com/search?" + urllib.parse.urlencode({"q": suggestion}),
                "summary": (
                    f'Google autocomplete suggestion expanded from seed "{seed}". '
                    "This is a query-discovery clue, not search volume or proof of buying."
                ),
                "source": "Google Autocomplete Suggestions",
                "metadata": {
                    "discovery_type": "autocomplete_expansion",
                    "seed_type": (
                        "outlier_seed_expansion"
                        if seed in OUTLIER_SEED_QUERIES
                        else "broad_consumer_market_seed"
                    ),
                    "seed_query": seed,
                    "evidence_limit": "suggestion_only_no_volume_or_purchase_confirmation",
                },
            } for suggestion in parse_google_suggest(payload, seed)]
        except Exception:
            return []

    # A wide seed set is useful only if one slow query cannot stall the entire scan.
    with ThreadPoolExecutor(max_workers=8) as executor:
        batches = list(executor.map(collect_seed, seeds))
    return [item for batch in batches for item in batch]
