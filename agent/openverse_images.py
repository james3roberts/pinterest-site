"""Find relevant CC0/public-domain photographs through Openverse (excluding Wikimedia)."""
from __future__ import annotations

import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image

API = "https://api.openverse.org/v1/images/"
_CACHE: dict[str, list[dict]] = {}
_CACHE_EXPIRES: dict[str, float] = {}
_NEXT_SEARCH_AT = 0.0


class OpenverseImageError(RuntimeError):
    pass


def has_verified_photo_provenance(alt_text: str) -> bool:
    """Accept only complete CC0/PDM attribution metadata with HTTPS source URLs."""
    value = str(alt_text or "").strip()
    if not value.startswith("Photo: "):
        return False
    header, marker, remainder = value.partition("; source ")
    if not marker:
        return False
    license_match = re.search(
        r"\((?:(?:CC0|PDM);\s*(?=https://creativecommons\.org/)|Pixabay;\s*(?=https://pixabay\.com/service/license-summary/))(https://[^)]+)\)$",
        header,
        flags=re.IGNORECASE,
    )
    source_url, image_marker, image_url = remainder.partition("; image ")
    if not license_match or not image_marker:
        return False
    for candidate in (license_match.group(1), source_url.strip(), image_url.strip()):
        parsed = urllib.parse.urlparse(candidate)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return False
    return True


def _tokens(value: str) -> set[str]:
    ignored = {
        "best", "top", "under", "with", "for", "the", "and", "from", "guide",
        "checklist", "before", "buying", "choose", "things", "think", "about",
        "what", "your", "this", "that", "2026", "simple", "questions", "compare",
        "shopping", "everyday", "common", "mistakes", "avoid", "features", "quick",
        "practical", "details", "narrow", "options", "save", "later", "right", "know",
    }
    words = {w for w in re.findall(r"[a-z0-9]+", str(value or "").lower())
             if len(w) > 2 and w not in ignored}
    normalized = set()
    for word in words:
        if word.endswith("ies") and len(word) > 4:
            normalized.add(word[:-3] + "y")
        elif word.endswith(("ches", "shes", "sses", "xes", "zes")) and len(word) > 4:
            normalized.add(word[:-2])
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            normalized.add(word[:-1])
        else:
            normalized.add(word)
    irregular = {
        "men": "man", "women": "woman", "children": "child", "people": "person",
        "glasses": "eyeglass", "sunglasses": "sunglass",
    }
    return {irregular.get(w, w) for w in normalized}



# Product nouns that should appear in an image title when the query names one.
# This intentionally favors fewer relevant photos over a larger batch of
# loosely related people, places, or decorative images.
_PRODUCT_ANCHORS = {
    "gift", "shoe", "boot", "sneaker", "glove", "sock", "bed", "collar",
    "leash", "toy", "bag", "backpack", "purse", "wallet", "organizer",
    "jacket", "coat", "sweater", "shirt", "pant", "jean", "dress",
    "blanket", "pillow", "mattress", "chair", "desk", "lamp", "watch",
    "headphone", "earbud", "camera", "bottle", "tumbler", "mug",
    "lunchbox", "cooler", "tent", "stroller", "carrier", "vacuum",
    "tool", "drill", "saw", "ladder", "grill", "pan", "pot",
    "eyeglass", "sunglass", "container", "candle", "diffuser", "keychain",
    "headwear", "hat", "beanie", "jewelry", "jewel", "charm", "pendant",
    "cup", "drinkware", "filter", "solar", "sticker", "book", "light",
    "cap", "dryer", "straightener", "curling", "iron", "seed", "compost", "bin",
    "car", "phone", "bike", "bicycle",
}


def _has_product_anchor_in_title(query: str, title: str) -> bool:
    """Reject metadata-only keyword matches when the image title misses the product."""
    query_tokens = _tokens(query)
    title_tokens = _tokens(title)
    anchors = query_tokens & _PRODUCT_ANCHORS
    return not anchors or bool(anchors & title_tokens)

def _search(query: str) -> list[dict]:
    key = re.sub(r"\s+", " ", query.strip().lower())
    now = time.monotonic()
    if key in _CACHE and (_CACHE[key] or now < _CACHE_EXPIRES.get(key, 0.0)):
        return _CACHE[key]

    global _NEXT_SEARCH_AT
    wait = _NEXT_SEARCH_AT - now
    if wait > 0:
        time.sleep(min(wait, 5.0))

    params = {
        "q": query[:200],
        "page_size": 20,  # Openverse caps anonymous requests at 20 results per page.
        "license": "cc0,pdm",
        "filter_dead": "true",
        "mature": "false",
        "extension": "jpg,jpeg,png,webp",
        "category": "photograph",
        "size": "large",
        # Openverse's provider identifier for Wikimedia is normally "wikimedia".
        # A client-side domain/provider check below is retained as a second guard.
        "excluded_source": "wikimedia",
    }
    headers = {
        "User-Agent": "JRC-Market-Hunter/1.0 (personal Pinterest content project)",
        "Accept": "application/json",
    }
    payload = None
    last_error = None
    for attempt in range(3):
        request = urllib.request.Request(
            API + "?" + urllib.parse.urlencode(params), headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise OpenverseImageError("Openverse search response exceeded the size limit")
            payload = json.loads(raw.decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            # If Openverse ever changes the provider slug, retry without the
            # server-side exclusion; the strict client-side Wikimedia filter remains.
            if exc.code == 400 and "excluded_source" in params:
                params.pop("excluded_source")
                continue
            last_error = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                delay = max(2.0, min(20.0, float(retry_after)))
            except (TypeError, ValueError):
                delay = 3.0 * (attempt + 1)
            _NEXT_SEARCH_AT = time.monotonic() + delay
            time.sleep(delay)
        except Exception as exc:
            last_error = exc
            break
    if payload is None:
        raise OpenverseImageError(f"Openverse image search failed: {last_error}")

    wanted = _tokens(query)
    ranked = []
    for item in (payload.get("results") or []):
        source = str(item.get("source") or item.get("provider") or "").casefold()
        provider = str(item.get("provider") or "").casefold()
        landing = str(item.get("foreign_landing_url") or "").casefold()
        image_url = str(item.get("url") or "")
        if "wikimedia" in source or "wikimedia" in provider or "wikimedia.org" in landing:
            continue
        if not image_url.startswith("https://"):
            continue
        license_name = str(item.get("license") or "").casefold()
        if license_name not in {"cc0", "pdm"}:
            continue
        creator = str(item.get("creator") or "").strip()
        attribution = str(item.get("attribution") or "").strip()
        width, height = int(item.get("width") or 0), int(item.get("height") or 0)
        if width < 500 or height < 350:
            continue
        title = str(item.get("title") or "").strip()
        license_url = str(item.get("license_url") or "").strip()
        source_url = str(item.get("foreign_landing_url") or "").strip()
        if not license_url.startswith("https://creativecommons.org/") or not source_url.startswith("https://"):
            continue
        tags = " ".join(
            str(tag.get("name") or "") for tag in (item.get("tags") or [])
            if isinstance(tag, dict)
        )
        if not _has_product_anchor_in_title(query, title):
            continue
        matched = wanted & _tokens(" ".join((title, tags)))
        # Multi-word product searches need two meaningful matches; a generic
        # subject-only photo (dog) must not pass for a product (dog beds).
        minimum_overlap = 2 if len(wanted) >= 2 else 1
        overlap = len(matched)
        if wanted and overlap < minimum_overlap:
            continue
        ranked.append((overlap, min(width * height, 20_000_000), {
            "image_url": image_url,
            "title": title or query,
            "description": tags,
            "creator": creator or "Unknown creator",
            "attribution": attribution,
            "license": license_name.upper(),
            "license_url": license_url,
            "source_url": source_url,
            "provider": str(item.get("provider") or ""),
            "source": str(item.get("source") or ""),
            "width": width,
            "height": height,
        }))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    _CACHE[key] = [row[2] for row in ranked]
    _CACHE_EXPIRES[key] = time.monotonic() + (6 * 60 * 60 if ranked else 20 * 60)
    _NEXT_SEARCH_AT = time.monotonic() + 1.0
    return _CACHE[key]


def find_openverse_photo(query: str, variant: int = 0, exclude_urls: list[str] | None = None) -> dict:
    """Return a validated, unused CC0/public-domain photo, never sourced from Wikimedia."""
    cleaned = re.sub(r"\s+", " ", str(query or "").strip())
    # Search the complete topic, then its meaningful words in original order.
    # Do not truncate to two words: that can discard the actual product type.
    ignored = {
        "best", "top", "under", "over", "for", "with", "the", "and", "from",
        "guide", "ideas", "reviews", "review", "buying", "cheap", "affordable",
        "2026", "2025",
    }
    words = [word for word in re.findall(r"[a-z0-9]+", cleaned.lower())
             if len(word) > 2 and word not in ignored]
    core_query = " ".join(words)
    candidates = [cleaned]
    if core_query and core_query.casefold() != cleaned.casefold():
        candidates.append(core_query)
    # Expand only to close product-specific phrases. This improves variety
    # without falling back to broad, unrelated category photography.
    query_tokens = _tokens(core_query or cleaned)
    expansions = []
    if "gift" in query_tokens:
        expansions.extend(("gift box", "wrapped gift", "gift packaging"))
    if "shoe" in query_tokens or "sneaker" in query_tokens:
        expansions.extend(("walking shoes", "running shoes", "sneakers shoes"))
    if "glove" in query_tokens:
        expansions.extend(("winter gloves", "work gloves", "leather gloves"))
    if "bed" in query_tokens:
        expansions.extend(("dog bed", "pet bed"))
    if "bag" in query_tokens or "backpack" in query_tokens:
        expansions.extend(("tote bag", "travel bag", "lunch bag"))
    if "hair" in query_tokens or "tool" in query_tokens:
        expansions.extend(("hair dryer", "hair straightener", "curling iron"))
    if "eyewear" in query_tokens:
        expansions.extend(("eyeglasses", "sunglasses"))
    if "fragrance" in query_tokens:
        expansions.extend(("scented candles", "home fragrance diffuser"))
    if "food" in query_tokens and "storage" in query_tokens:
        expansions.extend(("food storage containers", "glass food containers"))
    if "water" in query_tokens and "filter" in query_tokens:
        expansions.extend(("water filter pitcher", "faucet water filter"))
    if "solar" in query_tokens and "light" in query_tokens:
        expansions.extend(("solar garden lights", "solar pathway lights"))
    if "sticker" in query_tokens:
        expansions.extend(("vinyl stickers", "water bottle stickers"))
    if "bathroom" in query_tokens and "organizer" in query_tokens:
        expansions.extend(("bathroom storage organizer", "under sink organizer"))
    if "book" in query_tokens:
        expansions.extend(("workbook", "textbook"))
    if "keychain" in query_tokens:
        expansions.extend(("key ring", "keychain accessory"))
    if "jewelry" in query_tokens or "charm" in query_tokens:
        expansions.extend(("jewelry charms", "pendant necklace"))
    if "headwear" in query_tokens:
        expansions.extend(("baseball cap", "beanie hat"))
    candidates.extend(expansions)

    excluded = {str(value).strip() for value in (exclude_urls or []) if str(value).strip()}
    results = []
    seen_urls = set()
    for candidate in dict.fromkeys(x for x in candidates if x):
        for item in _search(candidate):
            image_url = str(item.get("image_url") or "")
            source_url = str(item.get("source_url") or "")
            if image_url and image_url not in seen_urls and image_url not in excluded and source_url not in excluded:
                seen_urls.add(image_url)
                results.append(item)
    if not results or variant < 0:
        raise OpenverseImageError(
            f"Only {len(results)} suitable non-Wikimedia Openverse photos matched '{query}'."
        )
    # A caller with a used-photo inventory gets the first remaining result;
    # otherwise variant indexes the stable search result set. Never wrap and
    # silently reuse a source photograph for another Pin.
    selection_index = 0 if excluded else variant
    if selection_index >= len(results):
        raise OpenverseImageError(
            f"Only {len(results)} distinct suitable photos matched '{query}'; "
            "refusing to reuse a photograph for another Pin."
        )
    item = results[selection_index]
    request = urllib.request.Request(
        item["image_url"],
        headers={"User-Agent": "JRC-Market-Hunter/1.0 (personal Pinterest content project)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise OpenverseImageError("Selected photograph exceeds the 8 MB safety limit")
        image = Image.open(io.BytesIO(raw))
        image.verify()
    except Exception as exc:
        raise OpenverseImageError(f"Selected Openverse photo could not be downloaded or validated: {exc}") from exc
    return {**item, "content": raw}
