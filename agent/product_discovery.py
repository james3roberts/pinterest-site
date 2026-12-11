"""Authorized eBay Browse API product discovery (discovery only; never affiliate-ready)."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
import urllib.request


TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"
_token_cache = {"value": "", "expires_at": 0.0}


class ProductProviderNotConfigured(RuntimeError):
    pass


def _json_request(url, *, method="GET", headers=None, data=None, opener=None):
    open_url = opener or urllib.request.urlopen
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with open_url(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def get_application_token(*, client_id=None, client_secret=None, opener=None, clock=None):
    client_id = (client_id if client_id is not None else os.getenv("EBAY_CLIENT_ID", "")).strip()
    client_secret = (client_secret if client_secret is not None else os.getenv("EBAY_CLIENT_SECRET", "")).strip()
    if not client_id or not client_secret:
        raise ProductProviderNotConfigured(
            "eBay Browse API is not configured. Add EBAY_CLIENT_ID and EBAY_CLIENT_SECRET to agent/.env."
        )
    current = (clock or time.time)()
    if _token_cache["value"] and _token_cache["expires_at"] > current + 120:
        return _token_cache["value"]
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    payload = urllib.parse.urlencode({"grant_type": "client_credentials", "scope": SCOPE}).encode()
    result = _json_request(TOKEN_URL, method="POST", data=payload, opener=opener, headers={
        "Authorization": f"Basic {basic}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    })
    token = str(result.get("access_token") or "")
    if not token:
        raise RuntimeError("eBay OAuth response did not contain an access token")
    _token_cache.update({"value": token, "expires_at": current + int(result.get("expires_in", 7200))})
    return token


def _item_record(item):
    price = item.get("price") or {}
    seller = item.get("seller") or {}
    shipping = item.get("shippingOptions") or []
    aspects = item.get("localizedAspects") or []
    brand = next((str(row.get("value") or "")[:120] for row in aspects
                  if str(row.get("name") or "").strip().lower() == "brand"), None)
    return {
        "provider_item_id": str(item.get("itemId") or ""),
        "product_title": str(item.get("title") or "").strip()[:500],
        "brand": brand,
        "item_url": str(item.get("itemWebUrl") or ""),
        "price": price.get("value"),
        "currency": price.get("currency"),
        "condition": item.get("condition"),
        "seller_username": seller.get("username"),
        "seller_feedback_percentage": seller.get("feedbackPercentage"),
        "seller_feedback_score": seller.get("feedbackScore"),
        "shipping_options": shipping[:2],
        "buying_options": item.get("buyingOptions") or [],
        "marketplace": "EBAY_US",
        "provider": "ebay_browse",
        "discovery_score": _score_item(item),
    }


def _score_item(item):
    score = 35.0
    if item.get("itemWebUrl", "").startswith("https://www.ebay.com/itm/"):
        score += 20
    if "FIXED_PRICE" in (item.get("buyingOptions") or []):
        score += 15
    if (item.get("condition") or "").lower() == "new":
        score += 10
    seller = item.get("seller") or {}
    try:
        if float(seller.get("feedbackPercentage", 0)) >= 98:
            score += 10
        if int(seller.get("feedbackScore", 0)) >= 100:
            score += 5
    except (TypeError, ValueError):
        pass
    if (item.get("price") or {}).get("value") is not None:
        score += 5
    return min(100, score)


def search_products(query, *, limit=12, opener=None):
    """Return normalized real listings. Listing data is discovery evidence, not verification."""
    token = get_application_token(opener=opener)
    params = urllib.parse.urlencode({"q": query, "limit": max(1, min(int(limit), 50)), "sort": "BEST_MATCH"})
    result = _json_request(
        f"{SEARCH_URL}?{params}",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": os.getenv("EBAY_MARKETPLACE_ID", "EBAY_US"),
            "Accept": "application/json",
        },
        opener=opener,
    )
    records = [_item_record(item) for item in result.get("itemSummaries", [])]
    records = [row for row in records if row["provider_item_id"] and row["product_title"]
               and urllib.parse.urlparse(row["item_url"]).scheme == "https"
               and (urllib.parse.urlparse(row["item_url"]).hostname or "").lower().endswith(".ebay.com")
               or (row["provider_item_id"] and row["product_title"]
                   and urllib.parse.urlparse(row["item_url"]).scheme == "https"
                   and (urllib.parse.urlparse(row["item_url"]).hostname or "").lower() == "ebay.com")]
    return sorted(records, key=lambda row: row["discovery_score"], reverse=True)
