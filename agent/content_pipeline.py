"""Deterministic, source-honest Pin copy for the zero-cost JRC pipeline.

These are shopping-guide creatives, not claims about a specific product listing.
Unknown facts stay unknown; the agent never invents prices, ratings, or features.
"""
from __future__ import annotations

import re


ANGLES = (
    ("Buying checklist", "What to Check Before Buying {topic}",
     "Use this practical checklist to compare {topic}. Look at fit, materials, useful features, care, warranty, and total cost before choosing."),
    ("Comparison guide", "{topic}: Features Worth Comparing",
     "Comparing {topic}? Start with the features that matter for your needs. Check specifications and current details directly with the seller."),
    ("Problem / solution", "Find the Right {topic} for Your Needs",
     "The right choice depends on how you plan to use it. Compare options for comfort, everyday use, durability, and value before buying."),
    ("Shopping tips", "Shopping for {topic}? Start Here",
     "A simple starting point for researching {topic}. Compare several options, read current product information, and check return policies before ordering."),
    ("Decision guide", "How to Choose {topic}",
     "Narrow down your choices with a few practical questions: what do you need, which features matter, and what fits your budget? Verify details before purchase."),
)


def clean_topic(value: str) -> str:
    """Turn a search phrase into a readable topic without adding product claims."""
    topic = re.sub(r"\\s+", " ", str(value or "")).strip(" -:|")
    topic = re.sub(r"^(?:best|top|cheap|affordable)\\s+", "", topic, flags=re.I)
    topic = re.sub(r"\\s+(?:reviews?|buying guide|comparison)$", "", topic, flags=re.I)
    return topic[:90].strip() or "Products Worth Comparing"


def build_pin_drafts(product_title: str) -> list[dict]:
    topic = clean_topic(product_title)
    rows = []
    for angle, title, description in ANGLES:
        rows.append({
            "title": title.format(topic=topic),
            "description": description.format(topic=topic),
            "creative_angle": angle,
            "pin_type": "commercial",
            "status": "draft",
            "destination_url": None,
            "keywords": [topic, "buying guide", "product comparison"],
            "agent_generated": True,
        })
    return rows
