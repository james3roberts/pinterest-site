"""Pinterest Trends API client for JRC Market Hunter.

Uses only the documented Pinterest v5 trending-keywords endpoint. This module
does not scrape Pinterest, publish content, or assume Shopping Trends metrics
are available through the API. API responses are retained as raw research so
the scoring layer can decide whether a keyword merits further investigation.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API_BASE = "https://api.pinterest.com/v5"
TRENDS_URL = "https://trends.pinterest.com/"


class PinterestAPIError(RuntimeError):
    """Safe-to-display Pinterest API failure without exposing credentials."""


def _access_token() -> str:
    token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    if not token:
        raise PinterestAPIError(
            "Missing PINTEREST_ACCESS_TOKEN. Add an approved Pinterest API "
            "test/access token to agent/.env; never commit it to Git."
        )
    return token


def _request_json(url: str, token: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "JRC-Market-Hunter/0.1",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        # Do not include request headers or token in exception messages.
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
        except Exception:
            detail = "No error detail returned."
        raise PinterestAPIError(
            f"Pinterest API returned HTTP {exc.code}: {detail}"
        ) from None
    except urllib.error.URLError as exc:
        raise PinterestAPIError(
            f"Could not reach Pinterest API: {exc.reason}"
        ) from None

    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PinterestAPIError("Pinterest API returned invalid JSON.") from None
    if not isinstance(data, dict):
        raise PinterestAPIError("Pinterest API returned an unexpected response.")
    return data


def _csv(values: list[str] | tuple[str, ...] | None) -> str | None:
    if not values:
        return None
    cleaned = [str(value).strip() for value in values if str(value).strip()]
    return ",".join(cleaned) if cleaned else None


def fetch_trending_keywords(
    *,
    region: str = "US",
    trend_type: str = "growing",
    limit: int = 50,
    interests: list[str] | None = None,
    genders: list[str] | None = None,
    ages: list[str] | None = None,
    normalize_against_group: bool = False,
) -> dict[str, Any]:
    """Fetch today's trending Pinterest keywords using the official v5 API.

    Pinterest documents a maximum of 50 results per request. The API currently
    returns today's trend results; time_series values are relative-interest
    observations, not absolute search volume or sales.
    """
    region = region.strip().upper()
    trend_type = trend_type.strip().lower()
    if not region or not region.isalpha() or len(region) != 2:
        raise ValueError("region must be a two-letter country code, e.g. US")
    if not trend_type or not trend_type.replace("_", "").isalnum():
        raise ValueError("trend_type must be a valid endpoint path segment")
    if not 1 <= int(limit) <= 50:
        raise ValueError("limit must be between 1 and 50")

    params: dict[str, str | int] = {"limit": int(limit)}
    for key, values in (
        ("interests", interests),
        ("genders", genders),
        ("ages", ages),
    ):
        value = _csv(values)
        if value:
            params[key] = value
    if normalize_against_group:
        params["normalize_against_group"] = "true"

    path = (
        f"/trends/keywords/{urllib.parse.quote(region, safe='')}"
        f"/top/{urllib.parse.quote(trend_type, safe='')}"
    )
    url = f"{API_BASE}{path}?{urllib.parse.urlencode(params)}"
    return _request_json(url, _access_token())


def to_research_items(
    response: dict[str, Any],
    *,
    region: str = "US",
    trend_type: str = "growing",
) -> list[dict[str, Any]]:
    """Convert API keywords to the worker's raw-research item shape."""
    trends = response.get("trends", [])
    if not isinstance(trends, list):
        raise PinterestAPIError("Pinterest Trends response has no trends list.")

    items: list[dict[str, Any]] = []
    for trend in trends:
        if not isinstance(trend, dict):
            continue
        keyword = str(trend.get("keyword") or "").strip()
        if not keyword:
            continue
        metrics = {
            key: trend.get(key)
            for key in ("pct_growth_wow", "pct_growth_mom", "pct_growth_yoy", "time_series")
            if key in trend
        }
        growth = ", ".join(
            f"{label}: {trend[key]}%"
            for key, label in (
                ("pct_growth_wow", "WoW growth"),
                ("pct_growth_mom", "MoM growth"),
                ("pct_growth_yoy", "YoY growth"),
            )
            if isinstance(trend.get(key), (int, float))
        )
        summary = (
            f"Pinterest trending keyword ({region}, {trend_type}). "
            f"{growth}. Relative-interest time series is retained in metadata."
        )
        items.append({
            "title": keyword,
            "url": TRENDS_URL,
            "summary": summary[:900],
            "source": "Pinterest Trends API",
            "metadata": {
                "record_type": "pinterest_trending_keyword",
                "region": region,
                "trend_type": trend_type,
                "metrics": metrics,
                "measurement_note": (
                    "Growth percentages are rounded and capped by Pinterest; "
                    "time_series is normalized relative interest, not absolute "
                    "search volume, outbound clicks, or confirmed purchases."
                ),
            },
        })
    return items
