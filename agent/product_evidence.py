"""Provider-neutral provenance helpers for product research candidates.

A discovery signal is not a verified listing. These helpers preserve the exact
research item that led to a candidate without promoting its claims to product facts.
"""
from __future__ import annotations

import re


def opportunity_source_fields(opportunity: dict, source_signal: dict | None) -> dict:
    """Build candidate fields that retain the opportunity's most recent source."""
    fields = {
        "research_notes": (
            f"Generated from {opportunity.get('niche') or 'an unclassified'} opportunity "
            f"(signal score {opportunity.get('score', 'unknown')}). "
            "This is a search lead only. Product details, ratings, reviews, delivery, "
            "and affiliate eligibility are unverified."
        )
    }
    if not source_signal:
        return fields

    source_name = source_signal.get("source_name") or "Unknown discovery source"
    source_url = source_signal.get("source_url") or "not supplied"
    headline = source_signal.get("headline") or opportunity.get("opportunity_title") or "not supplied"
    observed_at = source_signal.get("observed_at") or "not supplied"
    fields["research_item_id"] = source_signal["id"]
    fields["research_notes"] += (
        f" Originating evidence: {source_name}; headline: {headline}; "
        f"observed at: {observed_at}; source: {source_url}. "
        "The linked research record is discovery provenance, not listing verification."
    )
    return fields


AUTO_SCOUT_SOURCES = frozenset({
    "Google Trends RSS",
    "Pinterest Trends API",
})


def should_auto_scout(score: float, source_name: str) -> bool:
    """Require a trend source before automatically creating product-topic batches.

    Autocomplete is useful for expanding queries, but is not independent demand
    evidence. It remains visible as research and can be manually investigated.
    Unknown sources default to manual review until explicitly assessed.
    """
    try:
        numeric_score = float(score)
    except (TypeError, ValueError):
        return False
    return numeric_score >= 35 and str(source_name or "").strip() in AUTO_SCOUT_SOURCES


def next_render_attempt(task_input: dict | None, max_retries: int = 2) -> tuple[str, dict]:
    """Return a bounded retry state for transient local Pin-render failures."""
    updated = dict(task_input or {})
    try:
        attempts = max(0, int(updated.get("retry_count", 0)))
    except (TypeError, ValueError):
        attempts = 0
    if attempts < max_retries:
        updated["retry_count"] = attempts + 1
        return "pending", updated
    return "failed", updated


def is_amazon_host(host: str | None) -> bool:
    """Match the Amazon.com domain and its subdomains without accepting lookalikes."""
    value = str(host or "").strip().lower().rstrip(".")
    return value == "amazon.com" or value.endswith(".amazon.com")

def verified_amazon_product_url(candidate: dict | None) -> str:
    """Return a product URL only when an Amazon listing has an ASIN and verification timestamp."""
    import re
    from urllib.parse import urlparse

    row = candidate or {}
    asin = str(row.get("asin") or "").strip().upper()
    url = str(row.get("amazon_url") or "").strip()
    verified_at = row.get("listing_verified_at")
    if row.get("status") not in {"verified", "pin_drafts_created"} or not verified_at or not re.fullmatch(r"[A-Z0-9]{10}", asin):
        return ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"amazon.com", "www.amazon.com"}:
        return ""
    if not re.search(rf"/(?:dp|gp/product|gp/aw/d)/{re.escape(asin)}(?:[/?]|$)", parsed.path, re.I):
        return ""
    return url


def verified_amazon_affiliate_url(candidate: dict | None) -> str:
    """Return only an explicitly verified Amazon Associates destination."""
    from urllib.parse import parse_qs, urlparse

    row = candidate or {}
    if row.get("affiliate_status") != "eligible" or not row.get("affiliate_link_verified_at"):
        return ""
    url = str(row.get("affiliate_url") or "").strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not is_amazon_host(parsed.hostname):
        return ""
    tracking_ids = parse_qs(parsed.query).get("tag") or []
    if not any(str(value).strip() for value in tracking_ids):
        return ""
    asin = str(row.get("asin") or "").strip().upper()
    if asin and not re.search(rf"/(?:dp|gp/product|gp/aw/d)/{re.escape(asin)}(?:[/?]|$)", parsed.path, re.I):
        return ""
    return url

