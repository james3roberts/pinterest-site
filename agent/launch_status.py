#!/usr/bin/env python3
"""Print a sanitized snapshot of recent JRC Market Hunter work after startup."""
from __future__ import annotations

import sys


def collect_status(db_call) -> dict:
    tasks = db_call(
        "agent_tasks", "GET", None,
        "select=id,task_type,status,created_at,completed_at,error_message,result"
        "&order=created_at.desc&limit=12",
    ) or []
    pins = []
    pin_page_size = 1000
    pin_max_rows = 10000
    for offset in range(0, pin_max_rows, pin_page_size):
        page = db_call(
            "pinterest_pins", "GET", None,
            "select=id,title,description,pin_type,daily_slot,status,image_url,destination_url,created_at"
            f"&order=created_at.desc&limit={pin_page_size}&offset={offset}",
        ) or []
        pins.extend(page)
        if len(page) < pin_page_size:
            break
    pins_truncated = len(pins) >= pin_max_rows

    drafts = [pin for pin in pins if pin.get("status") == "draft"]
    approved_ready = [pin for pin in pins if pin.get("status") == "ready"]
    def is_informational(pin: dict) -> bool:
        # pin_type is the authoritative content type. daily_slot is a scheduling
        # position on newer records and must not override an explicit pin_type.
        pin_type = str(pin.get("pin_type") or "").casefold()
        if pin_type in {"informational", "commercial"}:
            return pin_type == "informational"
        return str(pin.get("daily_slot") or "commercial").casefold() == "informational"

    complete = [
        pin for pin in drafts
        if pin.get("image_url")
        and str(pin.get("title") or "").strip()
        and str(pin.get("description") or "").strip()
        and (is_informational(pin) or bool(pin.get("destination_url")))
    ]
    return {
        "tasks": tasks,
        "pins": pins,
        "pins_truncated": pins_truncated,
        "draft_count": len(drafts),
        "review_ready_count": len(complete),
        "approved_ready_count": sum(1 for pin in approved_ready if pin.get("image_url")),
        "missing_image_count": sum(1 for pin in drafts if not pin.get("image_url")),
        "missing_commercial_destination_count": sum(
            1 for pin in drafts
            if not is_informational(pin) and not pin.get("destination_url")
        ),
        "missing_commercial_destination_titles": [
            str(pin.get("title") or "Untitled")
            for pin in drafts if not is_informational(pin) and not pin.get("destination_url")
        ],
    }


def main() -> int:
    from worker import db, load_env

    load_env()
    try:
        report = collect_status(db)
    except Exception as exc:
        print(f"WARNING: Could not read the latest agent status: {type(exc).__name__}: {str(exc)[:400]}")
        return 1

    print("JRC Market Hunter — latest database status")
    print(
        "Drafts: {draft_count} | ready for review: {review_ready_count} | "
        "approved for manual upload: {approved_ready_count} | missing images: {missing_image_count} | "
        "commercial drafts missing destinations: {missing_commercial_destination_count}".format(**report)
    )
    if report["missing_commercial_destination_titles"]:
        print("Commercial drafts blocked from approval (missing destination):")
        for title in report["missing_commercial_destination_titles"][:10]:
            print("  - " + title.replace("\n", " ")[:120])
    if report["pins_truncated"]:
        print("WARNING: Pin inventory reached the 10,000-row safety limit; counts may be incomplete.")
    if report["tasks"]:
        print("Recent tasks:")
        for task in report["tasks"][:8]:
            task_type = task.get("task_type") or "unknown"
            line = f"  - {task_type}: {task.get('status') or 'unknown'}"
            result = task.get("result") if isinstance(task.get("result"), dict) else {}
            if task_type == "topic_pin_drafts" and result:
                line += (
                    f" — {result.get('pin_drafts_created', 0)} new Pins; "
                    f"{result.get('graphics_rendered', 0)} images rendered"
                )
            elif task_type == "pin_analytics_sync" and result:
                errors = result.get("errors") or []
                line += (
                    f" — {result.get('snapshots_saved', 0)}/{result.get('pins_checked', 0)} "
                    f"analytics snapshots; {len(errors)} errors"
                )
            if task.get("error_message"):
                line += " — " + str(task["error_message"]).replace("\n", " ")[:220]
            print(line)
    else:
        print("No agent tasks have been recorded yet.")

    if report["pins"]:
        print("Recent Pins:")
        for pin in report["pins"][:8]:
            kind = str(pin.get("pin_type") or "commercial")
            image = "image attached" if pin.get("image_url") else "image missing"
            destination = "destination set" if pin.get("destination_url") else "no destination"
            title = str(pin.get("title") or "Untitled").replace("\n", " ")[:90]
            print(f"  - [{pin.get('status')}] {kind}: {title} ({image}; {destination})")
    else:
        print("No Pins have been recorded yet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
