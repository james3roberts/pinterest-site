#!/usr/bin/env python3
"""Read-only, fresh Pin batch report with research relevance and manual-post fields."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import worker


def hashtags(title: str, keywords) -> str:
    stop = {"about", "after", "before", "best", "buying", "checklist", "choose",
            "choosing", "everyday", "guide", "ideas", "into", "more", "over",
            "product", "products", "shopping", "simple", "that", "their",
            "these", "this", "title", "tips", "what", "when", "with", "your"}
    terms = [title] + (keywords if isinstance(keywords, list) else [])
    words = " ".join(str(x) for x in terms).lower()
    tags = []
    for word in words.replace("/", " ").replace("&", " ").split():
        cleaned = "".join(ch for ch in word if ch.isalnum() or ch == "-").strip("-")
        if len(cleaned) > 2 and cleaned not in stop and cleaned not in tags:
            tags.append(cleaned)
        if len(tags) == 5:
            break
    return " ".join("#" + tag.replace("-", "") for tag in tags)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=36, help="freshness window (default: 36 hours)")
    args = parser.parse_args()
    worker.load_env()
    since = (datetime.now(timezone.utc) - timedelta(hours=max(1, args.hours))).isoformat().replace("+00:00", "Z")
    pins = worker.db(
        "pinterest_pins", "GET", None,
        "select=id,title,description,image_url,destination_url,status,created_at,"
        "creative_angle,keywords,pin_type,daily_slot,board_name,opportunity_id,planned_publish_date"
        f"&created_at=gte.{since}&status=in.(draft,ready)&order=created_at.desc&limit=100",
    ) or []
    opportunity_ids = sorted({str(p["opportunity_id"]) for p in pins if p.get("opportunity_id")})
    opportunities = {}
    if opportunity_ids:
        encoded = ",".join(opportunity_ids)
        rows = worker.db(
            "agent_opportunities", "GET", None,
            "select=id,niche,opportunity_title,score,score_explanation,evidence,source_urls,last_seen_at"
            f"&id=in.({encoded})&limit=200",
        ) or []
        opportunities = {str(row["id"]): row for row in rows}

    print(f"FRESH PIN BATCH — created within {args.hours} hours")
    print(f"Pins found: {len(pins)} | Commercial: {sum(1 for p in pins if str(p.get('daily_slot') or p.get('pin_type') or '').lower() != 'informational')} | Informational: {sum(1 for p in pins if str(p.get('daily_slot') or p.get('pin_type') or '').lower() == 'informational')}")
    print("READ ONLY — this report does not approve, publish, or change any records.")
    if not pins:
        print("No fresh draft/ready Pins in this window.")
        return 0

    for index, pin in enumerate(pins, 1):
        opp = opportunities.get(str(pin.get("opportunity_id")), {})
        score_explanation = opp.get("score_explanation")
        if isinstance(score_explanation, (dict, list)):
            explanation_text = json.dumps(score_explanation, ensure_ascii=False)
        else:
            explanation_text = str(score_explanation or "")
        evidence = opp.get("evidence")
        if isinstance(evidence, (dict, list)):
            evidence_text = json.dumps(evidence, ensure_ascii=False)
        else:
            evidence_text = str(evidence or "")
        sources = opp.get("source_urls") or []
        print("\n" + "=" * 72)
        print(f"{index}. [{str(pin.get('status') or '').upper()}] {pin.get('title') or '(untitled)'}")
        print(f"Created: {pin.get('created_at') or 'unknown'} | Slot: {pin.get('daily_slot') or pin.get('pin_type') or 'unspecified'}")
        print(f"BOARD: {pin.get('board_name') or '(not assigned)'}")
        print(f"TITLE: {pin.get('title') or ''}")
        print(f"DESCRIPTION: {pin.get('description') or ''}")
        print(f"HASHTAGS: {hashtags(pin.get('title') or '', pin.get('keywords'))}")
        print(f"IMAGE: {pin.get('image_url') or '(MISSING)'}")
        print(f"DESTINATION: {pin.get('destination_url') or '(NONE — informational only, or missing)'}")
        print(f"CREATIVE ANGLE: {pin.get('creative_angle') or '(not recorded)'}")
        print(f"KEYWORDS: {', '.join(pin.get('keywords') or []) if isinstance(pin.get('keywords'), list) else pin.get('keywords') or '(none)'}")
        print(f"RESEARCH TOPIC: {opp.get('opportunity_title') or '(opportunity record not linked)'}")
        print(f"NICHE: {opp.get('niche') or '(not recorded)'}")
        print(f"RELEVANCE / OPPORTUNITY SCORE: {opp.get('score') if opp.get('score') is not None else '(not recorded)'} / 100")
        print(f"WHY THIS SCORED: {explanation_text[:1800] if explanation_text else '(no score explanation stored)'}")
        print(f"RESEARCH EVIDENCE: {evidence_text[:1800] if evidence_text else '(no evidence stored)'}")
        if sources:
            print("SOURCES:")
            for source in sources[:5]:
                print(f"  - {source}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Fresh batch report failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
