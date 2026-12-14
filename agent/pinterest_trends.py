"""Pinterest Trends API client for JRC Market Hunter.

Uses official Pinterest v5 Shopping Category rankings, category details, and
growing-keyword endpoints. This module does not scrape Pinterest or publish
content. API responses are retained as raw research for downstream scoring.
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
    # Prefer the read-only Client Credentials token used for Trends. Fall
    # back to the user-authorized token for existing installations.
    token = (
        os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN", "").strip()
        or os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    )
    if not token:
        raise PinterestAPIError(
            "Missing PINTEREST_TRENDS_ACCESS_TOKEN (or PINTEREST_ACCESS_TOKEN). Configure the app ID and app "
            "secret locally, or add a valid Pinterest access token to agent/.env."
        )
    return token


def _request_json(url: str, token: str) -> Any:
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
    if not isinstance(data, (dict, list)):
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



def _response_rows(response: Any, key: str | None = None) -> list[dict[str, Any]]:
    """Accept Pinterest's documented bare-array responses and wrapped list responses."""
    rows = response.get(key, []) if isinstance(response, dict) and key else response
    if isinstance(rows, dict) and key is None:
        rows = rows.get("data", [])
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def fetch_trending_product_categories(
    *,
    region: str = "US",
    engagement_type: str = "ENGAGEMENT",
    verticals: list[str] | None = None,
    ages: list[str] | None = None,
    genders: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Fetch Pinterest's ranked shopping categories using the official v5 endpoint."""
    region = region.strip().upper()
    engagement_type = engagement_type.strip().upper()
    if region not in {"US", "GB+IE", "CA"}:
        raise ValueError("region must be US, GB+IE, or CA")
    if engagement_type not in {"ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"}:
        raise ValueError("engagement_type must be ENGAGEMENT, OUTBOUND_CLICK, or SAVE")
    params: list[tuple[str, str]] = [("region", region), ("engagement_type", engagement_type)]
    for key, values in (("verticals", verticals), ("ages", ages), ("genders", genders)):
        for value in values or []:
            cleaned = str(value).strip()
            if cleaned:
                params.append((key, cleaned))
    url = f"{API_BASE}/trends/product_categories/trending?{urllib.parse.urlencode(params)}"
    return _response_rows(_request_json(url, _access_token()))


def fetch_product_category_details(
    product_categories: list[str],
    *,
    region: str = "US",
    lookback_window: int = 365,
    engagement_type: str = "ENGAGEMENT",
) -> list[dict[str, Any]]:
    """Fetch demographic, related-search, and historical details for up to 20 categories."""
    categories = list(dict.fromkeys(str(value).strip() for value in product_categories if str(value).strip()))
    if not categories:
        return []
    if len(categories) > 20:
        categories = categories[:20]
    region = region.strip().upper()
    if region not in {"US", "GB+IE", "CA"}:
        raise ValueError("region must be US, GB+IE, or CA")
    if int(lookback_window) not in {90, 180, 365, 730}:
        raise ValueError("lookback_window must be 90, 180, 365, or 730")
    if engagement_type not in {"ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"}:
        raise ValueError("engagement_type must be ENGAGEMENT, OUTBOUND_CLICK, or SAVE")
    params = urllib.parse.urlencode(
        [("product_categories", category) for category in categories]
        + [("region", region), ("lookback_window", str(int(lookback_window))), ("engagement_type", engagement_type)]
    )
    url = f"{API_BASE}/trends/product_categories/details?{params}"
    return _response_rows(_request_json(url, _access_token()))



def fetch_featured_topics(*, region: str = "US", interest: str = "ALL") -> list[dict[str, Any]]:
    """Fetch Pinterest's editorially featured top topics for one interest and market."""
    region = region.strip().upper()
    interest = interest.strip().upper()
    allowed_interests = {
        "ALL", "ANIMALS", "ARCHITECTURE", "ART", "BEAUTY", "DIY_AND_CRAFTS",
        "EDUCATION", "EVENT_PLANNING", "FASHION", "FOOD_AND_DRINKS", "GARDENING",
        "HEALTH", "HOME_DECOR", "PARENTING", "TRAVEL", "WEDDING",
    }
    if region not in {"US", "GB+IE", "CA"}:
        raise ValueError("region must be US, GB+IE, or CA")
    if interest not in allowed_interests:
        raise ValueError("interest must be a supported Pinterest featured-topic interest")
    params = urllib.parse.urlencode({"region": region, "interest": interest})
    response = _request_json(f"{API_BASE}/trends/topics/featured?{params}", _access_token())
    # Pinterest's documented response is a list of market/interest envelopes,
    # each containing the actual topic records in its "trends" array.
    # Keep accepting a bare list of topic rows for compatibility with fixtures
    # and any future response normalization.
    if isinstance(response, list) and response and all(
        isinstance(row, dict) and isinstance(row.get("trends"), list) for row in response
    ):
        return [
            topic
            for envelope in response
            for topic in envelope.get("trends", [])
            if isinstance(topic, dict)
        ]
    if isinstance(response, dict) and isinstance(response.get("trends"), list):
        return [topic for topic in response["trends"] if isinstance(topic, dict)]
    return _response_rows(response)


def to_featured_topic_items(
    topic_rows: list[dict[str, Any]], *, region: str = "US", interest: str = "ALL"
) -> list[dict[str, Any]]:
    """Preserve featured topics and expand their related searches as separate leads."""
    output: list[dict[str, Any]] = []
    seen_searches: set[str] = set()
    for rank, topic in enumerate(topic_rows[:5], start=1):
        title = str(topic.get("title") or "").strip()
        if not title:
            continue
        topic_id = str(topic.get("id") or "").strip()
        growth = topic.get("percent_growth_mom")
        related = topic.get("related_searches") or []
        related = related if isinstance(related, list) else []
        output.append({
            "title": title, "url": TRENDS_URL,
            "summary": (
                f"Pinterest featured topic #{rank} for {interest} in {region}. "
                + (f"Month-over-month interest growth: {growth}%. " if isinstance(growth, (int, float)) else "")
                + "Editorial trend signal, not proof of product demand or sales."
            )[:900],
            "source": "Pinterest Featured Topics API",
            "metadata": {
                "record_type": "pinterest_featured_topic", "platform": "Pinterest",
                "region": region, "interest": interest, "featured_rank": rank,
                "pinterest_topic_id": topic_id, "percent_growth_mom": growth,
                "related_interests": topic.get("related_interests") or [],
                "related_searches": related[:8],
                "measurement_note": "Pinterest editorially featured topic and interest signals, not product-level clicks, purchases, or sales.",
            },
        })
        for search_rank, raw_term in enumerate(related[:8], start=1):
            term = str(raw_term or "").strip()
            key = term.casefold()
            if not term or len(term) > 240 or key in seen_searches:
                continue
            seen_searches.add(key)
            output.append({
                "title": term, "url": TRENDS_URL,
                "summary": (
                    f"Related search for Pinterest featured topic {title} (rank #{rank}) in {region}. "
                    "Featured-topic context is an interest signal, not product-level clicks or sales."
                )[:900],
                "source": "Pinterest Trends API",
                "metadata": {
                    "record_type": "pinterest_featured_related_search", "platform": "Pinterest",
                    "region": region, "interest": interest, "parent_featured_topic": title,
                    "parent_topic_id": topic_id, "featured_topic_rank": rank,
                    "related_search_rank": search_rank, "parent_topic_growth_mom": growth,
                    "qualified": False,
                    "measurement_note": "Related search from Pinterest's featured-topic endpoint; editorial interest context is not product-level search volume, clicks, purchases, or sales.",
                },
            })
    return output


def _category_title(value: str) -> str:
    return " ".join(part.capitalize() for part in str(value or "").replace("&", " and ").replace("_", " ").split())


def to_product_category_items(
    category_responses: list[Any],
    detail_rows: list[dict[str, Any]] | None = None,
    *,
    region: str = "US",
) -> list[dict[str, Any]]:
    """Combine engagement, outbound-click, save, and detail responses into one signal per category."""
    combined: dict[str, dict[str, Any]] = {}
    for response in category_responses:
        for row in _response_rows(response):
            category = str(row.get("product_category") or "").strip()
            if not category:
                continue
            item = combined.setdefault(category, {
                "category": category,
                "pinterest_product_category_id": row.get("pinterest_product_category_id"),
                "verticals": row.get("verticals") or [],
                "metrics": {},
            })
            metric = str(row.get("engagement_type") or "ENGAGEMENT").upper()
            item["metrics"][metric] = {
                "pct_change_mom": row.get("pct_change_mom"),
                "percent_relative_volume": row.get("percent_relative_volume"),
            }
    details_by_category = {
        str(row.get("product_category") or "").strip(): row
        for row in (detail_rows or []) if row.get("product_category")
    }
    output = []
    for category, item in combined.items():
        detail = details_by_category.get(category, {})
        metrics = item["metrics"]
        label = _category_title(category)
        highlights = detail.get("metrics_highlights") or {}
        detail_demographics = detail.get("demographics") or {}
        summary_parts = [f"Pinterest shopping category in {region}."]
        for key, label_metric in (("ENGAGEMENT", "engagement"), ("OUTBOUND_CLICK", "outbound clicks"), ("SAVE", "saves")):
            metric = metrics.get(key)
            detail_key = {"ENGAGEMENT": "engagement", "OUTBOUND_CLICK": "outbound_clicks", "SAVE": "pin_saves"}[key]
            pct = metric.get("pct_change_mom") if metric else (highlights.get(detail_key) or {}).get("pct_change_mom")
            if isinstance(pct, (int, float)):
                summary_parts.append(f"{label_metric} month-over-month change: {pct}%.")
        related = detail.get("related_searches") or []
        if related:
            summary_parts.append("Related searches: " + ", ".join(str(value) for value in related[:8]) + ".")
        output.append({
            "title": label,
            "url": TRENDS_URL,
            "summary": " ".join(summary_parts)[:900],
            "source": "Pinterest Shopping Categories API",
            "metadata": {
                "record_type": "pinterest_shopping_category",
                "platform": "Pinterest",
                "region": region,
                "pinterest_product_category": category,
                "pinterest_product_category_id": item.get("pinterest_product_category_id"),
                "verticals": item.get("verticals") or [],
                "metrics": metrics,
                "metrics_highlights": highlights,
                "demographics": detail_demographics,
                "related_searches": related,
                "time_series": detail.get("time_series") or {},
                "predicted_time_series": detail.get("predicted_time_series") or {},
                "has_prediction": bool(detail.get("has_prediction", False)),
                "qualified": False,
                "measurement_note": (
                    "Pinterest shopping-category engagement, outbound-click, save, and demographic signals. "
                    "These are platform interest signals, not confirmed purchases, sales, or product-level conversion data."
                ),
            },
        })
    # Turn Pinterest's category-level related searches into independent topic
    # leads. They retain their parent category and click/save context, but still
    # pass through the normal product-intent and product-category qualification
    # checks before they can trigger product research.
    seen_searches = set()
    for category, item in combined.items():
        detail = details_by_category.get(category, {})
        related = detail.get("related_searches") or []
        label = _category_title(category)
        for rank, raw_term in enumerate(related[:8], start=1):
            term = str(raw_term or "").strip()
            key = term.casefold()
            if not term or len(term) > 240 or key in seen_searches:
                continue
            seen_searches.add(key)
            metric_parts = []
            for metric_name, metric_label in (
                ("OUTBOUND_CLICK", "category outbound-click"),
                ("SAVE", "category save"),
                ("ENGAGEMENT", "category engagement"),
            ):
                values = item["metrics"].get(metric_name) or {}
                pct = values.get("pct_change_mom")
                if isinstance(pct, (int, float)):
                    metric_parts.append(f"{metric_label} change: {pct}% month over month")
            summary = (
                f"Pinterest related search for {label} in {region}. "
                + ("; ".join(metric_parts) + ". " if metric_parts else "")
                + "These are category-level Pinterest signals, not product-level clicks or confirmed sales."
            )
            output.append({
                "title": term,
                "url": TRENDS_URL,
                "summary": summary[:900],
                "source": "Pinterest Trends API",
                "metadata": {
                    "record_type": "pinterest_category_related_search",
                    "platform": "Pinterest",
                    "region": region,
                    "parent_product_category": category,
                    "parent_product_category_label": label,
                    "related_search_rank": rank,
                    "category_metrics": item["metrics"],
                    "metrics_highlights": detail.get("metrics_highlights") or {},
                    "qualified": False,
                    "measurement_note": (
                        "Related search came from a Pinterest shopping-category detail response. "
                        "Parent-category metrics are category-level interest signals, not product-level "
                        "search volume, outbound clicks, sales, or conversion data."
                    ),
                },
            })
    return output
