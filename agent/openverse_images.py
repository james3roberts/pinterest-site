"""Find reusable commercial-safe photographs via Openverse."""
from __future__ import annotations
import io
import json
import re
import urllib.parse
import urllib.request
from PIL import Image

API = "https://api.openverse.org/v1/images/"
_CACHE = {}

class OpenverseImageError(RuntimeError):
    pass

def _tokens(value):
    ignored = {"best","top","under","with","for","the","and","from","guide","checklist","before","buying","choose","things","think","about","what","your","this","that","2026","simple","questions","compare","shopping","everyday","common","mistakes","avoid","features","quick","practical","details","narrow","options","save","later","right","know"}
    words = {w for w in re.findall(r"[a-z0-9]+", str(value or "").lower()) if len(w) > 2 and w not in ignored}
    normalized = {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words}
    irregular = {"men": "man", "women": "woman", "children": "child", "people": "person"}
    return {irregular.get(w, w) for w in normalized}

def _search(query):
    key = re.sub(r"\s+", " ", query.strip().lower())
    if key in _CACHE:
        return _CACHE[key]
    params = urllib.parse.urlencode({
        "q": query[:180], "license": "cc0,pdm", "license_type": "commercial",
        "category": "photograph", "extension": "jpg,jpeg,png", "page_size": 20,
        "mature": "false", "filter_dead": "true",
    })
    req = urllib.request.Request(API + "?" + params, headers={
        "User-Agent": "JRC-Market-Hunter/1.0 (personal Pinterest content project)"
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise OpenverseImageError("Openverse response exceeded the size limit")
        results = json.loads(raw.decode("utf-8")).get("results", [])
    except Exception as exc:
        raise OpenverseImageError(f"Openverse image search failed: {exc}") from exc
    wanted = _tokens(query)
    ranked = []
    for item in results:
        if str(item.get("license") or "").lower() not in {"cc0", "pdm"}:
            continue
        url = str(item.get("url") or "")
        if not url.startswith("https://"):
            continue
        tags = " ".join(str(t.get("name") or "") for t in item.get("tags", []) if isinstance(t, dict))
        overlap = len(wanted & _tokens(" ".join((item.get("title") or "", tags))))
        width, height = int(item.get("width") or 0), int(item.get("height") or 0)
        if (wanted and overlap < min(2, len(wanted))) or width < 500 or height < 350:
            continue
        ranked.append((overlap, min(width * height, 20_000_000), item))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    _CACHE[key] = [row[2] for row in ranked]
    return _CACHE[key]

def find_openverse_photo(query, variant=0):
    results = _search(query)
    if variant < 0 or variant >= len(results):
        raise OpenverseImageError(f"Only {len(results)} suitable distinct CC0/public-domain photos found for '{query}'.")
    item = results[variant]
    req = urllib.request.Request(item["url"], headers={"User-Agent": "JRC-Market-Hunter/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise OpenverseImageError("Selected photo exceeds the 8 MB safety limit")
        image = Image.open(io.BytesIO(raw))
        image.verify()
    except Exception as exc:
        raise OpenverseImageError(f"Selected photo could not be downloaded or validated: {exc}") from exc
    return {
        "content": raw,
        "title": str(item.get("title") or query),
        "creator": str(item.get("creator") or "Unknown creator"),
        "license": str(item.get("license") or "").upper(),
        "license_url": str(item.get("license_url") or ""),
        "source_url": str(item.get("foreign_landing_url") or ""),
        "image_url": str(item.get("url") or ""),
    }
