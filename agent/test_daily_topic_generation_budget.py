import unittest
from unittest.mock import patch

import worker


class InformationalPinBudgetTests(unittest.TestCase):
    def test_only_https_linked_commercial_pins_earn_informational_allowance(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": "linked-1", "pin_type": "commercial",
                     "destination_url": "https://retailer.example/item/1"},
                    {"id": "linked-2", "pin_type": "commercial",
                     "destination_url": "https://retailer.example/item/2"},
                    {"id": "unlinked-1", "pin_type": "commercial",
                     "destination_url": None},
                    {"id": "info-1", "pin_type": "informational",
                     "destination_url": None},
                ]
            return []

        with patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}), \
             patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 0)
        query = next(query for table, method, _, query in calls
                     if table == "pinterest_pins" and method == "GET")
        self.assertIn("destination_url", query)

    def test_ten_linked_commercial_pins_allow_one_informational_pin(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": f"commercial-{index}", "pin_type": "commercial",
                     "destination_url": f"https://retailer.example/item/{index}"}
                    for index in range(10)
                ]
            return []

        with patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}), \
             patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 1)

    def test_topic_generation_does_not_queue_linkless_informational_pins(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-1",
                    "opportunity_title": "Insulated lunch bags",
                    "niche": "Kitchen",
                    "status": "approved",
                    "score": 60,
                }]
            if table == "pinterest_pins" and method == "GET":
                return []
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertEqual(result["informational_budget_remaining"], 0)
        self.assertFalse(any(
            table == "agent_tasks" and method == "POST"
            for table, method, _, _ in calls
        ))


if __name__ == "__main__":
    unittest.main()
