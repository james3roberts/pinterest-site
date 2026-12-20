#!/usr/bin/env python3
"""Read-only report of JRC Pin board assignments vs known/live Pinterest boards."""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import worker
from board_strategy import (
    KNOWN_EXISTING_BOARDS,
    board_description,
    board_for_topic,
    board_match_names,
    normalize_board_name,
)
from pinterest_publisher import list_boards


def pin_board(pin: dict) -> str:
    return str(pin.get("board_name") or "").strip() or board_for_topic(pin.get("title") or "")


def board_match_status(target: str, boards: list[dict]) -> tuple[str, str]:
    aliases = board_match_names(target)
    matches = [
        board for board in boards
        if normalize_board_name(board.get("name", "")) in aliases
    ]
    public = [board for board in matches if str(board.get("privacy") or "PUBLIC").upper() == "PUBLIC"]
    exact_public = [board for board in public if normalize_board_name(board.get("name", "")) == normalize_board_name(target)]
    if exact_public:
        return "EXACT PUBLIC BOARD EXISTS", str(exact_public[0].get("name") or target)
    if public:
        return "ALIAS MATCH — CONFIRM EXACT NAME", str(public[0].get("name") or target)
    if matches:
        known_unknown = [
            board for board in matches
            if str(board.get("privacy") or "").upper() not in {"PUBLIC", "SECRET", "PRIVATE"}
        ]
        if known_unknown:
            return "LIVE STATUS NOT VERIFIED — CHECK MANUALLY", str(known_unknown[0].get("name") or target)
        return "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED", str(matches[0].get("name") or target)
    return "CREATE PUBLIC BOARD", ""


def main() -> int:
    worker.load_env()
    # Always inspect the production account when OAuth is configured.
    os.environ["PINTEREST_ENVIRONMENT"] = "production"
    live_verified = False
    boards = []
    try:
        token = worker.get_pinterest_access_token()
        boards = list_boards(access_token=token)
        live_verified = True
    except Exception as exc:
        # The owner supplied these existing board names. Keep manual board
        # planning usable without OAuth, while clearly labeling the limitation.
        print(f"Pinterest live-board check unavailable: {exc}")
        print("Using the three owner-confirmed boards for planning only; live account status is not verified.")
        boards = [{"name": name, "privacy": "UNKNOWN"} for name in KNOWN_EXISTING_BOARDS]

    # Use the worker's bounded pagination helper so the report does not silently
    # omit approved Pins or drafts after Supabase's first 1,000-row page.
    pins = worker.db_all(
        "pinterest_pins",
        "select=id,title,board_name,status&status=in.(draft,ready)&order=created_at.asc,id.asc",
        max_rows=50000,
    )
    if len(pins) >= 50000:
        print("WARNING: report reached its 50,000-Pin safety limit; additional rows may exist. Narrow the report or raise the limit before treating this inventory as complete.")

    print("\n=== EXISTING PINTEREST BOARDS ===")
    if live_verified:
        if not boards:
            print("No boards were returned by Pinterest.")
        for board in sorted(boards, key=lambda item: str(item.get("name") or "").casefold()):
            privacy = str(board.get("privacy") or "PUBLIC").upper()
            print(f"- {board.get('name') or '(unnamed)'} [{privacy}]")
    else:
        for name in KNOWN_EXISTING_BOARDS:
            print(f"- {name} [OWNER-CONFIRMED; LIVE STATUS NOT VERIFIED]")

    ready = [pin for pin in pins if pin.get("status") == "ready"]
    drafts = [pin for pin in pins if pin.get("status") == "draft"]

    def print_board_group(name: str, rows: list[dict], heading: str) -> None:
        status, actual_name = board_match_status(name, boards)
        print(f"\n{status}: {name}")
        if actual_name and actual_name != name:
            print(f"  Pinterest's actual board name: {actual_name}")
        if status == "LIVE STATUS NOT VERIFIED — CHECK MANUALLY":
            print("  Confirm the board exists and is public in Pinterest before posting.")
        elif status in {"CREATE PUBLIC BOARD", "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED"}:
            print("  CREATE THIS PUBLIC BOARD BEFORE POSTING")
            print(f"  Suggested description: {board_description(name)}")
        for pin in rows:
            print(f"  - {pin.get('title') or '(untitled Pin)'}")

    ready_groups: dict[str, list[dict]] = {}
    for pin in ready:
        ready_groups.setdefault(pin_board(pin), []).append(pin)
    print("\n=== APPROVED PINS — BOARD INSTRUCTIONS ===")
    if not ready_groups:
        print("No approved Pins are currently ready for manual posting.")
    for name, rows in sorted(ready_groups.items()):
        print_board_group(name, rows, "approved")

    draft_groups: dict[str, list[dict]] = {}
    for pin in drafts:
        draft_groups.setdefault(pin_board(pin), []).append(pin)
    print("\n=== DRAFTS — NOT APPROVED, DO NOT POST ===")
    if not draft_groups:
        print("No unapproved drafts.")
    for name, rows in sorted(draft_groups.items()):
        status, actual_name = board_match_status(name, boards)
        print(f"- {name}: {len(rows)} draft(s) [{status}]")
        if status == "LIVE STATUS NOT VERIFIED — CHECK MANUALLY":
            print("  Confirm the board exists and is public in Pinterest before posting.")
        elif status in {"CREATE PUBLIC BOARD", "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED"}:
            print(f"  Proposed description: {board_description(name)}")

    print("\nREAD-ONLY REPORT: no boards were created and no Pins or database rows were changed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Board inventory report failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
