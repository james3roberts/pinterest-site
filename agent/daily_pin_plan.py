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

    Existing assignments consume capacity by their actual slot positions. Missing
    or duplicate legacy positions are reserved into the first free legal slot,
    preventing the planner from reusing a position or exceeding DB constraints.
    """
    maximums = {
        "commercial": MAX_COMMERCIAL_SLOT_POSITION,
        "informational": MAX_INFORMATIONAL_SLOT_POSITION,
    }
    counts: dict[tuple[str, str], set[int]] = {}

    def reserve(day: str, kind: str, preferred: int | None = None) -> None:
        maximum = maximums[kind]
        occupied = counts.setdefault((day, kind), set())
        if preferred is not None and 1 <= preferred <= maximum and preferred not in occupied:
            occupied.add(preferred)
            return
        for position in range(1, maximum + 1):
            if position not in occupied:
                occupied.add(position)
                return

    for pin in planned:
        day = str(pin.get("planned_publish_date") or "")[:10]
        kind = str(pin.get("pin_type") or "commercial").casefold()
        if not day or kind not in maximums:
            continue
        try:
            preferred = int(pin.get("daily_slot_position"))
        except (TypeError, ValueError):
            preferred = None
        reserve(day, kind, preferred)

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
    for kind, rows, requested_limit in (
        ("commercial", commercial, commercial_per_day),
        ("informational", informational, informational_per_day),
    ):
        limit = min(maximums[kind], max(0, int(requested_limit)))
        cursor = 0
        for offset in range(max(1, int(horizon_days))):
            day = (start_date + timedelta(days=offset)).isoformat()
            occupied = counts.setdefault((day, kind), set())
            available = [position for position in range(1, limit + 1) if position not in occupied]
            take = min(len(available), len(rows) - cursor)
            for position in available[:take]:
                pin = rows[cursor]
                cursor += 1
                assignments.append({
                    "id": pin["id"],
                    "planned_publish_date": day,
                    "daily_slot": kind,
                    "daily_slot_position": position,
                })
                occupied.add(position)
            if cursor >= len(rows):
                break
    return assignments
