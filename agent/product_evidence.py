"""Provider-neutral provenance helpers for product research candidates.

A discovery signal is not a verified listing. These helpers preserve the exact
research item that led to a candidate without promoting its claims to product facts.
"""
from __future__ import annotations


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
