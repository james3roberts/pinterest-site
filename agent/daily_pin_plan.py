"""Deterministic daily Pin publishing plan; planning never approves or publishes."""
from __future__ import annotations
from datetime import date, timedelta

COMMERCIAL_PER_DAY = 5
INFORMATIONAL_PER_DAY = 2

# These hard limits must stay in sync with pinterest_pins_daily_slot_check.
MAX_COMMERCIAL_SLOT_POSITION = 5
MAX_INFORMATIONAL_SLOT_POSITION = 3


def build_daily_assignments(unplanned: list[dict], planned: list[dict], start_date: date,
                            commercial_per_day: int = COMMERCIAL_PER_DAY,
                            informational_per_day: int = INFORMATIONAL_PER_DAY,
                            horizon_days: int = 30) -> list[dict]:
    """Assign unplanned draft Pins to the next available daily content slots.

    Existing assignments consume capacity. Only the requested content type is
    counted against its own quota; no status is changed and no Pin is approved.
    """
    counts: dict[tuple[str, str], int] = {}
    for pin in planned:
        day = str(pin.get("planned_publish_date") or "")[:10]
        kind = str(pin.get("pin_type") or "commercial").casefold()
        if day and kind in {"commercial", "informational"}:
            key = (day, kind)
            counts[key] = counts.get(key, 0) + 1

    def sort_key(pin: dict):
        return (str(pin.get("created_at") or ""), str(pin.get("id") or ""))

    commercial = sorted(
        [p for p in unplanned if str(p.get("pin_type") or "commercial").casefold() == "commercial"],
        key=sort_key,
    )
    informational = sorted(
        [p for p in unplanned if str(p.get("pin_type") or "").casefold() == "informational"],
        key=sort_key,
    )
    assignments = []
    for kind, rows, limit in (
        ("commercial", commercial, min(MAX_COMMERCIAL_SLOT_POSITION, max(0, int(commercial_per_day)))),
        ("informational", informational, min(MAX_INFORMATIONAL_SLOT_POSITION, max(0, int(informational_per_day)))),
    ):
        cursor = 0
        for offset in range(max(1, int(horizon_days))):
            day = (start_date + timedelta(days=offset)).isoformat()
            used = counts.get((day, kind), 0)
            available = max(0, limit - used)
            for position in range(used, used + min(available, len(rows) - cursor)):
                pin = rows[cursor]
                cursor += 1
                assignments.append({
                    "id": pin["id"],
                    "planned_publish_date": day,
                    "daily_slot": kind,
                    "daily_slot_position": position + 1,
                })
            if cursor >= len(rows):
                break
    return assignments
