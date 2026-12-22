"""Conservative, editable JRC guide drafts generated from a product-topic candidate.

These guides are frameworks for evaluating a category/topic. They intentionally
make no product-specific performance, price, review, or availability claims.
"""
from __future__ import annotations

import re
from content_pipeline import category_checks


def _text(value: str) -> dict:
    return {"type": "text", "text": value}


def _paragraph(value: str) -> dict:
    return {"type": "paragraph", "content": [_text(value)]}


def _heading(value: str, level: int = 2) -> dict:
    return {"type": "heading", "attrs": {"level": level}, "content": [_text(value)]}


def _list(items: tuple[str, ...] | list[str]) -> dict:
    return {
        "type": "bulletList",
        "content": [
            {"type": "listItem", "content": [_paragraph(item)]}
            for item in items
        ],
    }


def _slug(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.casefold())).strip("-")


def build_article_draft(topic: str, candidate_id: str, opportunity_id: str | None = None) -> dict:
    """Return a draft article row ready for the existing articles table."""
    topic = re.sub(r"\s+", " ", str(topic or "")).strip()[:70] or "Products Worth Comparing"
    checks = category_checks(topic)
    title = f"How to Choose {topic}: A Practical Buying Guide"
    excerpt = (
        f"A practical checklist for comparing {topic}. Learn which details to verify, "
        "how to compare overall value, and what to check before placing an order."
    )
    nodes = [
        _paragraph(
            f"Choosing between {topic} starts with understanding what you need the item to do. "
            "This guide gives you a repeatable way to compare options using the details shown "
            "by the seller, rather than relying on assumptions or promotional wording."
        ),
        _heading("Start with how you will use it"),
        _paragraph(
            f"Write down the main job you expect {topic} to handle, where and how often you "
            "will use it, and any limits that matter in your situation. A clear use case helps "
            "you separate necessary features from extras you may never use."
        ),
        _heading("Compare the details that affect fit"),
        _paragraph(
            "Use the same checklist for every option so you are comparing like with like. "
            "For this topic, pay particular attention to:"
        ),
        _list(checks),
        _paragraph(
            "Confirm each detail on the exact model or variation you are considering. Product "
            "families can contain different sizes, materials, configurations, or included items."
        ),
        _heading("Read the full listing, not just the headline"),
        _paragraph(
            "Check the specifications, dimensions, compatibility information, included "
            "accessories, care instructions, and any stated limitations. If an important "
            "detail is missing or unclear, treat it as unknown until the seller confirms it. "
            "Do not assume that a photograph or a short marketing description answers every question."
        ),
        _heading("Compare the total value"),
        _paragraph(
            "Look beyond the displayed price. Check shipping, required accessories, replacement "
            "parts or consumables, maintenance needs, and the return policy. Compare the same "
            "configuration and quantity across sellers, and recheck current prices before ordering."
        ),
        _heading("Check the seller and purchase terms"),
        _list([
            "Confirm the seller, item condition, and exact model or variation.",
            "Read the return window and any conditions that apply to opened or used items.",
            "Check whether a warranty is offered, who provides it, and what it covers.",
            "Review delivery estimates and availability at the time you are ready to order.",
            "Keep a copy of the order details and the product specifications shown at checkout.",
        ]),
        _heading("Questions to answer before you buy"),
        _list([
            f"Does this option meet the main need I identified for {topic}?",
            "Are the dimensions, materials, compatibility, and included items clear?",
            "What extra costs or ongoing maintenance should I account for?",
            "Can I return it if it does not meet the stated requirements?",
            "Have I compared equivalent models and checked the current seller information?",
        ]),
        _heading("A simple final checklist"),
        _paragraph(
            "Choose the option that best matches your actual use, has specifications you can "
            "verify, and comes with purchase terms you understand. If a critical fact cannot "
            "be confirmed, pause and get clarification instead of guessing."
        ),
        _paragraph(
            "Editorial note: This is a general buying framework for the topic, not a review or "
            "endorsement of a specific product. JRC has not verified individual listings, "
            "prices, ratings, availability, or product performance. Product recommendations "
            "and affiliate links are added only after the relevant details and eligibility "
            "have been checked."
        ),
    ]
    slug = f"{_slug(topic)[:55]}-guide-{str(candidate_id).replace('-', '')[:8].lower()}"
    return {
        "title": title[:150],
        "slug": slug,
        "excerpt": excerpt,
        "content": {"type": "doc", "content": nodes},
        "status": "draft",
        "seo_title": title[:60],
        "seo_description": excerpt[:160],
        "product_candidate_id": candidate_id,
        "opportunity_id": opportunity_id,
        "agent_generated": True,
    }


def build_opportunity_article_draft(topic: str, opportunity_id: str) -> dict:
    """Build a public evergreen buying guide for an approved market opportunity."""
    opportunity_id = str(opportunity_id or "").strip()
    if not opportunity_id:
        raise ValueError("An opportunity ID is required to build a public guide.")
    row = build_article_draft(topic, opportunity_id, opportunity_id)
    row["product_candidate_id"] = None
    row["status"] = "published"
    row["slug"] = f"{_slug(topic)[:55]}-guide-{opportunity_id.replace('-', '')[:8].lower()}"
    row["seo_title"] = row["title"][:60]
    row["seo_description"] = row["excerpt"][:160]
    return row
