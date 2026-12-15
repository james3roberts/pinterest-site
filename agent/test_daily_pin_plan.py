import unittest
from datetime import date
from daily_pin_plan import build_daily_assignments


class DailyPinPlanTests(unittest.TestCase):
    def make(self, kind, count):
        return [{"id": f"{kind}-{i}", "pin_type": kind, "created_at": f"2026-12-{i+1:02d}"} for i in range(count)]

    def test_default_daily_capacity_is_five_commercial_and_two_info(self):
        rows = self.make("commercial", 8) + self.make("informational", 4)
        plan = build_daily_assignments(rows, [], date(2026, 12, 6))
        day_one = [p for p in plan if p["planned_publish_date"] == "2026-12-06"]
        self.assertEqual(sum(p["daily_slot"] == "commercial" for p in day_one), 5)
        self.assertEqual(sum(p["daily_slot"] == "informational" for p in day_one), 2)
        self.assertEqual(len(plan), 12)

    def test_existing_assignments_consume_capacity_and_fill_next_day(self):
        planned = [{"planned_publish_date": "2026-12-06", "pin_type": "commercial"} for _ in range(4)]
        rows = self.make("commercial", 3)
        plan = build_daily_assignments(rows, planned, date(2026, 12, 6))
        self.assertEqual([p["planned_publish_date"] for p in plan], ["2026-12-06", "2026-12-07", "2026-12-07"])
        self.assertEqual([p["daily_slot_position"] for p in plan], [5, 1, 2])

    def test_informational_and_commercial_quotas_are_independent(self):
        rows = self.make("commercial", 6) + self.make("informational", 3)
        plan = build_daily_assignments(rows, [], date(2026, 12, 6))
        first = [p for p in plan if p["planned_publish_date"] == "2026-12-06"]
        self.assertEqual(len(first), 7)
        self.assertEqual(sum(p["daily_slot"] == "informational" for p in first), 2)

    def test_requested_limits_cannot_exceed_database_slot_constraints(self):
        rows = self.make("commercial", 8) + self.make("informational", 5)
        plan = build_daily_assignments(
            rows, [], date(2026, 12, 6),
            commercial_per_day=100, informational_per_day=100,
        )
        day_one = [p for p in plan if p["planned_publish_date"] == "2026-12-06"]
        commercial_positions = [p["daily_slot_position"] for p in day_one if p["daily_slot"] == "commercial"]
        informational_positions = [p["daily_slot_position"] for p in day_one if p["daily_slot"] == "informational"]
        self.assertEqual(commercial_positions, [1, 2, 3, 4, 5])
        self.assertEqual(informational_positions, [1, 2, 3])
        self.assertTrue(all(p["daily_slot_position"] <= 5 for p in plan if p["daily_slot"] == "commercial"))
        self.assertTrue(all(p["daily_slot_position"] <= 3 for p in plan if p["daily_slot"] == "informational"))

    def test_sparse_existing_positions_are_filled_without_collisions(self):
        planned = [
            {
                "planned_publish_date": "2026-12-06",
                "pin_type": "informational",
                "daily_slot_position": 1,
            },
            {
                "planned_publish_date": "2026-12-06",
                "pin_type": "informational",
                "daily_slot_position": 3,
            },
        ]
        rows = self.make("informational", 2)
        plan = build_daily_assignments(rows, planned, date(2026, 12, 6))
        self.assertEqual(
            [(p["planned_publish_date"], p["daily_slot_position"]) for p in plan],
            [("2026-12-06", 2), ("2026-12-07", 1)],
        )

    def test_invalid_legacy_position_is_repaired_in_memory_before_new_assignments(self):
        planned = [{
            "planned_publish_date": "2026-12-06",
            "pin_type": "informational",
            "daily_slot_position": 4,
        }]
        rows = self.make("informational", 2)
        plan = build_daily_assignments(
            rows, planned, date(2026, 12, 6), informational_per_day=3
        )
        self.assertEqual([p["daily_slot_position"] for p in plan], [2, 3])
        self.assertTrue(all(p["daily_slot_position"] <= 3 for p in plan))

    def test_order_is_stable_and_only_known_types_are_planned(self):
        rows = self.make("commercial", 2) + self.make("informational", 1) + [{"id": "other", "pin_type": "unknown"}]
        plan = build_daily_assignments(rows, [], date(2026, 12, 6))
        self.assertNotIn("other", [p["id"] for p in plan])
        self.assertEqual([p["id"] for p in plan[:2]], ["commercial-0", "commercial-1"])


if __name__ == "__main__":
    unittest.main()
