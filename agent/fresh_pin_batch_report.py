#!/usr/bin/env python3
"""Read-only report of fresh Pins and their manual-publishing details."""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import worker
from manualPin import build_manual_pin_fields


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=36, help="freshness window (default: 36 hours)")
    args = parser.parse_args()
    worker.load_env()
    since = (datetime.now(timezone.utc) - timedelta(hours=max(1, args.hours))).isoformat().replace("+00:00", "Z")
    pins = worker.db(
        "pinterest_pins", "GET", None,
        "select=id,title,description,image_url,destination_url,status,created_at,"
        "creative_angle,keywords,pin_type,daily_slot,board_name,planned_publish_date"
        f"&created_at=gte.{since}&status=in.(draft,ready)&order=created_at.desc&limit=100",
    ) or []

    print(f"FRESH PIN BATCH — created within {args.hours} hours")
    print(f"Pins found: {len(pins)}")
    print("READ ONLY — this report does not approve, publish, or change any records.")
    if not pins:
        print("No fresh draft/ready Pins in this window.")
        return 0

    for index, pin in enumerate(pins, 1):
        fields = build_manual_pin_fields(
            title=pin.get("title") or "",
            description=pin.get("description") or "",
            keywords=pin.get("keywords") or [],
            destinationUrl=pin.get("destination_url") or "",
            boardName=pin.get("board_name") or "",
            informational=str(pin.get("daily_slot") or pin.get("pin_type") or "").lower() == "informational",
        )
        print("\\n" + "=" * 72)
        print(f"{index}. [{str(pin.get('status') or '').upper()}] {pin.get('title') or '(untitled)'}")
        print(f"Created: {pin.get('created_at') or 'unknown'}")
        print(f"BOARD: {fields['boardName'] or '(NOT ASSIGNED — MUST FIX)'}")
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
