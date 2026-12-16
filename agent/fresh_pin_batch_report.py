#!/usr/bin/env python3
"""Read-only report of fresh Pins and their manual-publishing details."""
from __future__ import annotations
import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import worker

def board_for_topic(topic):
    value = str(topic or "").lower()
    rules = [
        (r"\\b(?:gift|gifts|present|stocking stuffer)\\b", [
            (r"\\b(?:women|woman|mom|mother|wife|her)\\b", "Gift Ideas for Women"),
            (r"\\b(?:men|man|dad|father|husband|him)\\b", "Gift Ideas for Men"),
            (r"\\b(?:kids|children|child|teen)\\b", "Gift Ideas for Kids"),
        ], "Gift Ideas"),
        (r"\\b(?:work glove|work gloves|workwear|construction|tool|tools|drill|saw|safety vest)\\b", [], "Work Gear & Tools"),
        (r"\\b(?:dog|cat|pet|puppy|kitten)\\b", [], "Pet Essentials"),
        (r"\\b(?:kitchen|cookware|blender|air fryer|coffee maker|lunch bag|lunch bags|food storage)\\b", [], "Kitchen Finds"),
        (r"\\b(?:home|storage|organizer|shelf|lamp|bedding|furniture)\\b", [], "Home & Organization"),
        (r"\\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\\b", [], "Beauty & Self-Care"),
        (r"\\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\\b", [], "Tech & Everyday Gadgets"),
        (r"\\b(?:shoe|shoes|boot|boots|sneaker|sneakers|sock|socks|clothing|fashion|apparel)\\b", [], "Style & Everyday Essentials"),
        (r"\\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\\b", [], "Fitness & Outdoor Gear"),
    ]
    for pattern, subrules, fallback in rules:
        if re.search(pattern, value):
            for subpattern, board in subrules:
                if re.search(subpattern, value):
                    return board
            return fallback
    return "Everyday Buying Guides"


def assigned_board(pin):
    stored = str(pin.get("board_name") or "").strip()
    if stored:
        return stored
    primary = board_for_topic(pin.get("title"))
    if primary not in {"Everyday Buying Guides", "Gift Ideas"}:
        return primary
    context = " ".join([
        str(pin.get("description") or ""),
        str(pin.get("creative_angle") or ""),
        " ".join(pin.get("keywords") or []) if isinstance(pin.get("keywords"), list) else str(pin.get("keywords") or ""),
    ])
    secondary = board_for_topic(context)
    return secondary if secondary not in {"Everyday Buying Guides", "Gift Ideas"} else primary


def manual_fields(pin):
    title = str(pin.get("title") or "").strip()
    description = str(pin.get("description") or "").strip()
    keywords = pin.get("keywords") or []
    destination = str(pin.get("destination_url") or "").strip()
    board = assigned_board(pin)
    source_terms = " ".join([title] + (keywords if isinstance(keywords, list) else []))
    stop_words = {"about", "after", "before", "best", "buying", "checklist", "choose", "choosing", "everyday", "guide", "ideas", "into", "more", "over", "product", "products", "shopping", "simple", "that", "their", "these", "this", "title", "tips", "what", "when", "with", "your"}
    words = "".join(ch.lower() if ch.isalnum() or ch.isspace() or ch == "-" else " " for ch in source_terms).split()
    tags = []
    for word in words:
        word = word.strip("-")
        if len(word) > 2 and word not in stop_words and word not in tags:
            tags.append(word)
        if len(tags) == 5:
            break
    informational = str(pin.get("daily_slot") or pin.get("pin_type") or "").lower() == "informational"
    return {"title": title, "description": description,
            "hashtags": " ".join("#" + tag.replace("-", "") for tag in tags),
            "destination": destination or ("Not set" if not informational else ""),
            "boardName": board}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=36, help="freshness window (default: 36 hours)")
    args = parser.parse_args()
    worker.load_env()
    since = (datetime.now(timezone.utc) - timedelta(hours=max(1, args.hours))).isoformat().replace("+00:00", "Z")
    pins = worker.db(
        "pinterest_pins", "GET", None,
        "select=id,title,description,image_url,destination_url,status,created_at,"
        "keywords,pin_type,daily_slot,board_name,planned_publish_date,creative_angle"
        f"&created_at=gte.{since}&status=in.(draft,ready)&order=created_at.desc&limit=100",
    ) or []
    print(f"FRESH PIN BATCH — created within {args.hours} hours")
    print(f"Pins found: {len(pins)}")
    print("READ ONLY — this report does not approve, publish, or change any records.")
    if not pins:
        print("No fresh draft/ready Pins in this window.")
        return 0
    for index, pin in enumerate(pins, 1):
        fields = manual_fields(pin)
        print("\n" + "=" * 72)
        print(f"{index}. [{str(pin.get('status') or '').upper()}] {pin.get('title') or '(untitled)'}")
        print(f"Created: {pin.get('created_at') or 'unknown'}")
        print(f"BOARD: {fields['boardName']}")
        print(f"TITLE: {fields['title']}")
        print(f"DESCRIPTION: {fields['description']}")
        print(f"HASHTAGS: {fields['hashtags']}")
        print(f"IMAGE: {pin.get('image_url') or '(MISSING — DO NOT APPROVE)'}")
        print(f"DESTINATION: {fields['destination'] or '(NO LINK — informational Pin)'}")
        print(f"TYPE: {pin.get('daily_slot') or pin.get('pin_type') or 'unspecified'}")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Fresh Pin report failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
