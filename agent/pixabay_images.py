"""Find free Pixabay photos showing the type of product named in a topic."""
from __future__ import annotations

import hashlib
import io
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

from openverse_images import _tokens

API = "https://pixabay.com/api/?"
LICENSE_URL = "https://pixabay.com/service/license-summary/"
CACHE_DIR = Path.home() / ".cache" / "jrc-pixabay"
_USED: set[str] = set()


def _get(url: str, limit: int) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "JRC-Market-Hunter/1.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Pixabay response exceeded the size limit")
    return raw


# Words that describe the shopper or the listing rather than what a photo must show.
_OPTIONAL = {"men", "women", "mens", "womens", "man", "woman", "gift", "idea", "cheap", "new", "good"}
# Subjects that make a product photo misleading unless the topic asks for them.
_SUBJECTS = {"dog", "puppy", "cat", "kitten", "pet", "animal", "baby", "child", "kid",
             "woman", "man", "girl", "boy", "people", "person", "model", "wedding"}


def is_relevant(query: str, tags: str) -> bool:
    """Every important topic word must be tagged, with no unrelated person or animal."""
    wanted, seen = _tokens(query), _tokens(tags)
    required = wanted - _OPTIONAL
    return bool(required) and required <= seen and not ((seen & _SUBJECTS) - wanted)


def _search(query: str, key: str) -> list:
    """Pixabay requires search results to be cached for 24 hours, across restarts too."""
    cache = CACHE_DIR / (hashlib.sha256(query.encode()).hexdigest() + ".json")
    if cache.exists() and time.time() - cache.stat().st_mtime < 86400:
        return json.loads(cache.read_text(encoding="utf-8"))
    params = urllib.parse.urlencode({
        "key": key, "q": query[:100], "image_type": "photo", "safesearch": "true", "per_page": 30,
    })
    hits = json.loads(_get(API + params, 2 * 1024 * 1024)).get("hits") or []
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(hits), encoding="utf-8")
    return hits


def find_pixabay_photo(query: str, exclude_urls: list[str] | None = None) -> dict | None:
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    query = " ".join(query.split())
    if not key or not query:
        return None
    excluded = set(exclude_urls or []) | _USED
    wanted = _tokens(query)
    for item in sorted(_search(query, key), key=lambda p: -len(wanted & _tokens(p.get("tags") or ""))):
        source = str(item.get("pageURL") or "")
        image_url = str(item.get("largeImageURL") or "")
        tags = str(item.get("tags") or "")
        if not source.startswith("https://") or not image_url.startswith("https://"):
            continue
        if source in excluded or image_url in excluded or not is_relevant(query, tags):
            continue
        raw = _get(image_url, 8 * 1024 * 1024)
        Image.open(io.BytesIO(raw)).verify()
        _USED.add(source)
        return {
            "title": tags.replace(";", ",")[:150] or query,
            "creator": str(item.get("user") or "Unknown").replace(";", ","),
            "license": "Pixabay", "license_url": LICENSE_URL,
            "source_url": source, "image_url": image_url, "content": raw,
        }
    return None
