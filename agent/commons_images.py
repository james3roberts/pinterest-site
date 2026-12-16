"""Find matching CC0/public-domain photographs through Wikimedia Commons."""
from __future__ import annotations

import html
import io
import json
import re
import urllib.parse
import urllib.request
import time

from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
_CACHE: dict[str, list[dict]] = {}
_CACHE_EXPIRES: dict[str, float] = {}
_NEXT_SEARCH_AT = 0.0


class CommonsImageError(RuntimeError):
    pass


def _plain(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).strip()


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
    normalized = {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words}
    irregular = {"men": "man", "women": "woman", "children": "child", "people": "person"}
    return {irregular.get(w, w) for w in normalized}


def _metadata(ext: dict, key: str) -> str:
    value = ext.get(key)
    if isinstance(value, dict):
        return _plain(value.get("value") or "")
    return _plain(value or "")


def _search(query: str) -> list[dict]:
    key = re.sub(r"\s+", " ", query.strip().lower())
    now = time.monotonic()
    if key in _CACHE and (_CACHE[key] or now < _CACHE_EXPIRES.get(key, 0.0)):
        return _CACHE[key]
    global _NEXT_SEARCH_AT
    wait = _NEXT_SEARCH_AT - now
    if wait > 0:
        time.sleep(min(wait, 8.0))
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "maxlag": 5,
        "formatversion": 2,
        "generator": "search",
        "gsrsearch": query[:180],
        "gsrnamespace": 6,
        "gsrlimit": 30,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": 1600,
        "iiextmetadatalanguage": "en",
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Attribution|AttributionRequired|Copyrighted|Restrictions|ImageDescription|ObjectName",
    })
    request = urllib.request.Request(
        API + "?" + params,
        headers={
            "User-Agent": "JRC-Market-Hunter/1.0 (personal Pinterest content project)",
            "Accept": "application/json",
        },
    )
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise CommonsImageError("Wikimedia Commons search response exceeded the size limit")
            payload = json.loads(raw.decode("utf-8"))
            pages = (payload.get("query") or {}).get("pages") or []
            _NEXT_SEARCH_AT = time.monotonic() + 2.0
            break
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code != 429 or attempt == 2:
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                delay = max(3.0, min(30.0, float(retry_after)))
            except (TypeError, ValueError):
                delay = 5.0 * (attempt + 1)
            _NEXT_SEARCH_AT = time.monotonic() + delay
            time.sleep(delay)
        except Exception as exc:
            last_error = exc
            break
    if last_error is not None:
        raise CommonsImageError(f"Wikimedia Commons image search failed: {last_error}") from last_error

    wanted = _tokens(query)
    ranked = []
    for page in pages:
        info_rows = page.get("imageinfo") or []
        if not info_rows:
            continue
        info = info_rows[0]
        ext = info.get("extmetadata") or {}
        license_name = _metadata(ext, "LicenseShortName")
        license_key = license_name.casefold().replace("-", " ").replace("_", " ")
        # Allow CC0/public domain and CC BY only. Exclude NonCommercial,
        # NoDerivatives, and ShareAlike licenses from this composite artwork.
        is_cc0_or_pd = "cc0" in license_key or "public domain" in license_key
        is_cc_by = bool(re.search(r"\bcc\s*by\b", license_key)) and not any(
            term in license_key for term in ("nc", "nd", "sa", "noncommercial", "noderivatives", "sharealike")
        )
        if not (is_cc0_or_pd or is_cc_by):
            continue
        attribution_required = _metadata(ext, "AttributionRequired").casefold()
        creator = _metadata(ext, "Artist")
        attribution = _metadata(ext, "Attribution")
        if attribution_required in {"true", "yes", "1"} and not (creator or attribution):
            continue
        restrictions = _metadata(ext, "Restrictions").casefold()
        if restrictions and restrictions not in {"none", "no restrictions", "[]"}:
            continue
        image_url = str(info.get("thumburl") or info.get("url") or "")
        if not image_url.startswith("https://"):
            continue
        mime = str(info.get("mime") or "").lower()
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        width, height = int(info.get("width") or 0), int(info.get("height") or 0)
        if width < 500 or height < 350:
            continue
        title = _plain(page.get("title") or "").removeprefix("File:")
        description = _metadata(ext, "ImageDescription") or _metadata(ext, "ObjectName")
        overlap = len(wanted & _tokens(" ".join((title, description))))
        if wanted and overlap < 1:
            continue
        ranked.append((overlap, min(width * height, 20_000_000), {
            "image_url": image_url,
            "title": title,
            "description": description,
            "creator": _metadata(ext, "Artist") or "Unknown creator",
            "attribution": _metadata(ext, "Attribution"),
            "license": license_name,
            "license_url": _metadata(ext, "LicenseUrl"),
            "source_url": str(info.get("descriptionurl") or ""),
            "width": width,
            "height": height,
        }))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    _CACHE[key] = [row[2] for row in ranked]
    _CACHE_EXPIRES[key] = time.monotonic() + (6 * 60 * 60 if ranked else 20 * 60)
    return _CACHE[key]


def find_commons_photo(query: str, variant: int = 0) -> dict:
    """Return a validated CC0/public-domain photo and its source/license metadata."""
    candidates = [re.sub(r"\s+", " ", str(query or "").strip())]
    words = [w for w in candidates[0].split() if w.lower() not in {
        "best", "top", "under", "for", "with", "the", "and", "guide", "ideas",
        "reviews", "review", "buying", "cheap", "affordable"
    }]
    if len(words) > 2:
        candidates.append(" ".join(words[:2]))
    results = []
    for candidate in dict.fromkeys(x for x in candidates if x):
        results = _search(candidate)
        if results:
            break
    if variant < 0 or variant >= len(results):
        raise CommonsImageError(
            f"Only {len(results)} suitable CC0/public-domain photos matched '{query}'."
        )
    item = results[variant]
    request = urllib.request.Request(
        item["image_url"],
        headers={"User-Agent": "JRC-Market-Hunter/1.0 (personal Pinterest content project)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise CommonsImageError("Selected photograph exceeds the 8 MB safety limit")
        image = Image.open(io.BytesIO(raw))
        image.verify()
    except Exception as exc:
        raise CommonsImageError(f"Selected Commons photo could not be downloaded or validated: {exc}") from exc
    return {**item, "content": raw}
