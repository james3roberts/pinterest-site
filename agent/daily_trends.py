"""Publish Pinterest's current top shopping categories for the Today screen.

Run this file to refresh now and print the list.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from datetime import datetime, timezone

from pinterest_trends import _category_title, fetch_trending_product_categories

PATH = "jrc-pins/trends/shopping.json"
REFRESH_SECONDS = 6 * 3600
_last = 0.0


def top_categories(rows: list[dict], limit: int = 20) -> list[dict]:
    """Rank by monthly growth, like Pinterest's Shopping Trends page. The API sends volume order."""
    found: dict[str, dict] = {}
    for row in rows:
        name = _category_title(row.get("product_category") or "")
        if name and name not in found:
            found[name] = {"name": name, "rise": row.get("pct_change_mom")}
    return sorted(found.values(), key=lambda item: -(item["rise"] or 0))[:limit]


def publish() -> list[dict]:
    categories = top_categories(fetch_trending_product_categories(region="US", engagement_type="OUTBOUND_CLICK"))
    if not categories:
        raise RuntimeError("Pinterest returned no shopping categories; keeping the previous list.")
    body = json.dumps({"updated": datetime.now(timezone.utc).isoformat(), "categories": categories}).encode()
    key = os.getenv("SUPABASE_SECRET_KEY") or os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"apikey": key, "Content-Type": "application/json", "x-upsert": "true", "cache-control": "max-age=300"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/object/" + PATH,
                                     data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()
    return categories


def publish_if_due(get_token) -> None:
    global _last
    if time.time() - _last < REFRESH_SECONDS:
        return
    get_token()
    count = len(publish())
    _last = time.time()
    print(f"Today screen trends updated: {count} categories")


if __name__ == "__main__":
    import worker

    worker.load_env()
    worker.get_pinterest_trends_access_token()
    for rank, item in enumerate(publish(), start=1):
        print(f"{rank:>2}. {item['name']}  {item['rise']}%")
