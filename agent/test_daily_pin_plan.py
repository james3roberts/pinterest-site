import unittest
from datetime import date
from daily_pin_plan import build_daily_assignments


class DailyPinPlanTests(unittest.TestCase):
    def make(self, kind, count):
        return [{"id": f"{kind}-{i}", "pin_type": kind, "created_at": f"2026-12-{i+1:02d}"} for i in range(count)]

    def test_default_daily_capacity_is_five_commercial_and_ten_info(self):
        rows = self.make("commercial", 8) + self.make("informational", 4)
        plan = build_daily_assignments(rows, [], date(2026, 12, 6))
        day_one = [p for p in plan if p["planned_publish_date"] == "2026-12-06"]
        self.assertEqual(sum(p["daily_slot"] == "commercial" for p in day_one), 5)
        self.assertEqual(sum(p["daily_slot"] == "informational" for p in day_one), 4)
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
        self.assertEqual(len(first), 8)
        self.assertEqual(sum(p["daily_slot"] == "informational" for p in first), 3)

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
        self.assertEqual(informational_positions, [1, 2, 3, 4, 5])
        self.assertTrue(all(p["daily_slot_position"] <= 5 for p in plan if p["daily_slot"] == "commercial"))
        self.assertTrue(all(p["daily_slot_position"] <= 10 for p in plan if p["daily_slot"] == "informational"))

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
            [("2026-12-06", 2), ("2026-12-06", 4)],
        )

    def test_invalid_legacy_position_is_repaired_in_memory_before_new_assignments(self):
        planned = [{
            "planned_publish_date": "2026-12-06",
            "pin_type": "informational",
            "daily_slot_position": 11,
        }]
        rows = self.make("informational", 2)
        plan = build_daily_assignments(
            rows, planned, date(2026, 12, 6), informational_per_day=10
        )
        self.assertEqual([p["daily_slot_position"] for p in plan], [2, 3])
        self.assertTrue(all(p["daily_slot_position"] <= 10 for p in plan))

    def test_order_is_stable_and_only_known_types_are_planned(self):
        rows = self.make("commercial", 2) + self.make("informational", 1) + [{"id": "other", "pin_type": "unknown"}]
        plan = build_daily_assignments(rows, [], date(2026, 12, 6))
        self.assertNotIn("other", [p["id"] for p in plan])
        self.assertEqual([p["id"] for p in plan[:2]], ["commercial-0", "commercial-1"])

    def test_same_product_family_is_spread_across_days_and_other_families_fill_slots(self):
        rows = [
            {"id": f"shoe-{i}", "pin_type": "commercial", "created_at": f"2026-12-{i+1:02d}", "topic_family": "shoes"}
            for i in range(5)
        ] + [
            {"id": f"bag-{i}", "pin_type": "commercial", "created_at": f"2026-12-{i+1:02d}", "topic_family": "handbags"}
            for i in range(5)
        ]
        plan = build_daily_assignments(rows, [], date(2026, 12, 6), commercial_per_day=5)
        per_day = {}
        for item in plan:
            key = (item["planned_publish_date"], item["id"].split("-")[0])
            per_day[key] = per_day.get(key, 0) + 1
        self.assertTrue(all(count <= 3 for count in per_day.values()))
        day_one = [item for item in plan if item["planned_publish_date"] == "2026-12-06"]
        self.assertEqual(len(day_one), 5)
        self.assertEqual({item["id"].split("-")[0] for item in day_one}, {"shoe", "bag"})

    def test_family_limit_is_shared_across_commercial_and_informational_slots(self):
        planned = [
            {"planned_publish_date": "2026-12-06", "pin_type": "commercial",
             "daily_slot_position": i, "topic_family": "shoes"}
            for i in range(1, 4)
        ]
        rows = [
            {"id": "shoe-info", "pin_type": "informational", "created_at": "2026-12-01",
             "topic_family": "shoes"},
            {"id": "bag-info", "pin_type": "informational", "created_at": "2026-12-02",
             "topic_family": "handbags"},
        ]
        plan = build_daily_assignments(rows, planned, date(2026, 12, 6))
        by_id = {item["id"]: item["planned_publish_date"] for item in plan}
        self.assertEqual(by_id["bag-info"], "2026-12-06")
        self.assertEqual(by_id["shoe-info"], "2026-12-07")


    def test_family_normalization_keeps_lunch_bags_separate_from_handbags(self):
        from daily_pin_plan import normalize_topic_family
        self.assertEqual(normalize_topic_family("Best crossbody handbags"), "handbags")
        self.assertEqual(normalize_topic_family("Insulated lunch bags"), "lunch bags")
        self.assertEqual(normalize_topic_family("Wide width walking shoes"), "shoes")

    def test_existing_family_assignments_count_toward_daily_soft_limit(self):
        planned = [
            {"planned_publish_date": "2026-12-06", "pin_type": "commercial", "daily_slot_position": 1, "topic_family": "shoes"},
            {"planned_publish_date": "2026-12-06", "pin_type": "commercial", "daily_slot_position": 2, "topic_family": "shoes"},
            {"planned_publish_date": "2026-12-06", "pin_type": "commercial", "daily_slot_position": 3, "topic_family": "shoes"},
        ]
        rows = [
            {"id": "shoe-new", "pin_type": "commercial", "created_at": "2026-12-01", "topic_family": "shoes"},
            {"id": "bag-new", "pin_type": "commercial", "created_at": "2026-12-02", "topic_family": "handbags"},
        ]
        plan = build_daily_assignments(rows, planned, date(2026, 12, 6))
        self.assertEqual([(item["id"], item["planned_publish_date"]) for item in plan],
                         [("bag-new", "2026-12-06"), ("shoe-new", "2026-12-07")])


    def test_gift_budget_variants_share_one_calendar_family(self):
        from daily_pin_plan import normalize_topic_family
        self.assertEqual(normalize_topic_family("Best gift ideas under 250"), "gift ideas")
        self.assertEqual(normalize_topic_family("Best gift ideas under 1500"), "gift ideas")

    def test_socks_audience_and_condition_variants_share_one_calendar_family(self):
        from daily_pin_plan import normalize_topic_family
        self.assertEqual(normalize_topic_family("Common socks for men"), "socks")
        self.assertEqual(normalize_topic_family("Socks for plantar fasciitis"), "socks")
        self.assertEqual(normalize_topic_family("Socks for sweaty feet"), "socks")


if __name__ == "__main__":
    unittest.main()
