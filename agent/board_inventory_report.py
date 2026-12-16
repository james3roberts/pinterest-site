#!/usr/bin/env python3
"""Read-only report of JRC Pin board assignments vs the live Pinterest account."""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import worker
from board_strategy import (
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
        if normalize_board_name(board.get("name", "")) in aliases and board.get("id")
    ]
    public = [board for board in matches if str(board.get("privacy") or "PUBLIC").upper() == "PUBLIC"]
    exact_public = [board for board in public if normalize_board_name(board.get("name", "")) == normalize_board_name(target)]
    if exact_public:
        return "EXACT PUBLIC BOARD EXISTS", str(exact_public[0].get("name") or target)
    if public:
        return "ALIAS MATCH — CONFIRM EXACT NAME", str(public[0].get("name") or target)
    if matches:
        return "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED", str(matches[0].get("name") or target)
    return "CREATE PUBLIC BOARD", ""


def main() -> int:
    worker.load_env()
    # This report must inspect the real account, never the isolated sandbox.
    os.environ["PINTEREST_ENVIRONMENT"] = "production"
    token = worker.get_pinterest_access_token()
    boards = list_boards(access_token=token)
    pins = worker.db(
        "pinterest_pins",
        "GET",
        None,
        "select=id,title,board_name,status&status=in.(draft,ready)&order=created_at.asc&limit=1000",
    ) or []

    print("\n=== EXISTING PINTEREST ACCOUNT BOARDS ===")
    if not boards:
        print("No boards were returned by Pinterest.")
    for board in sorted(boards, key=lambda item: str(item.get("name") or "").casefold()):
        privacy = str(board.get("privacy") or "PUBLIC").upper()
        print(f"- {board.get('name') or '(unnamed)'} [{privacy}]")

    ready = [pin for pin in pins if pin.get("status") == "ready"]
    drafts = [pin for pin in pins if pin.get("status") == "draft"]
    groups: dict[str, list[dict]] = {}
    for pin in ready:
        groups.setdefault(pin_board(pin), []).append(pin)

    print("\n=== APPROVED PINS — EXACT BOARD ASSIGNMENTS ===")
    if not groups:
        print("No approved Pins are currently ready for manual posting.")
    for name, rows in sorted(groups.items()):
        status, actual_name = board_match_status(name, boards)
        print(f"\n{status}: {name}")
        if actual_name and actual_name != name:
            print(f"  Pinterest's actual board name: {actual_name}")
        if status in {"CREATE PUBLIC BOARD", "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED"}:
            print(f"  Suggested description: {board_description(name)}")
        for pin in rows:
            print(f"  - {pin.get('title') or '(untitled Pin)'}")

    draft_groups: dict[str, int] = {}
    for pin in drafts:
        name = pin_board(pin)
        draft_groups[name] = draft_groups.get(name, 0) + 1
    print("\n=== DRAFTS — NOT APPROVED, DO NOT POST ===")
    if not draft_groups:
        print("No unapproved drafts.")
    for name, count in sorted(draft_groups.items()):
        print(f"- {name}: {count} draft(s)")

    print("\nREAD-ONLY REPORT: no boards were created and no Pins or database rows were changed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Board inventory could not be completed: {exc}", file=sys.stderr)
        print("Check Pinterest OAuth (boards:read) and the local agent/.env configuration.", file=sys.stderr)
        raise SystemExit(1)
