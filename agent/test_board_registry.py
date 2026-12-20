import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import worker


class BoardRegistryTests(unittest.TestCase):
    def test_existing_board_settings_are_preserved(self):
        existing = {
            "board_name": "Dog Beds & Pet Comfort",
            "slug": "dog-beds-pet-comfort",
            "description": "Owner-edited description",
            "daily_target": 7,
            "is_active": True,
        }
        with patch.object(worker, "db", return_value=[existing]) as db:
            result = worker.ensure_board_setting("Dog Beds & Pet Comfort")
        self.assertEqual(result, existing)
        db.assert_called_once()
        self.assertIn("board_name=eq.Dog%20Beds%20%26%20Pet%20Comfort", db.call_args.args[3])

    def test_new_board_is_registered_with_a_default_daily_target(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_board_settings" and method == "POST":
                return [payload]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_board_setting("Baby Travel Essentials")

        self.assertEqual(result["board_name"], "Baby Travel Essentials")
        self.assertEqual(result["slug"], "baby-travel-essentials")
        self.assertEqual(result["daily_target"], 2)
        self.assertTrue(any(table == "agent_board_settings" and method == "POST"
                            for table, method, _, _ in calls))

    def test_daily_board_budget_counts_only_that_board_and_informational_pins(self):
        captured = []
        def fake_db(table, method="GET", payload=None, query=""):
            captured.append(query)
            return [{"id": "pin-1", "status": "draft"}, {"id": "pin-2", "status": "ready"}, {"id": "pin-3", "status": "manual_published", "manual_published_at": datetime.now(timezone.utc).isoformat()}]

        with patch.object(worker, "db", side_effect=fake_db):
            remaining = worker.remaining_board_daily_pin_budget("Dog Beds & Pet Comfort", 5)

        self.assertEqual(remaining, 2)
        self.assertTrue(any("board_name=eq.Dog%20Beds%20%26%20Pet%20Comfort" in query for query in captured))
        self.assertTrue(any("pin_type=eq.informational" in query for query in captured))
        self.assertTrue(any("published_at" in query and "manual_published_at" in query for query in captured))


    def test_information_pin_budget_defaults_to_multi_board_capacity(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(
            worker, "_daily_pin_created_count", return_value=7
        ):
            self.assertEqual(worker.remaining_informational_pin_budget(), 33)

    def test_information_pin_budget_has_a_safe_configurable_ceiling(self):
        with patch.dict("os.environ", {"INFO_PIN_DAILY_LIMIT": "250"}), patch.object(
            worker, "_daily_pin_created_count", return_value=0
        ):
            self.assertEqual(worker.remaining_informational_pin_budget(), 100)

    def test_information_pin_budget_never_goes_below_zero(self):
        with patch.dict("os.environ", {"INFO_PIN_DAILY_LIMIT": "12"}), patch.object(
            worker, "_daily_pin_created_count", return_value=15
        ):
            self.assertEqual(worker.remaining_informational_pin_budget(), 0)


if __name__ == "__main__":
    unittest.main()
