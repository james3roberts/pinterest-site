import unittest
from unittest.mock import patch

import worker


class InformationalPinBudgetTests(unittest.TestCase):
    def test_informational_allowance_is_two_per_local_day_by_default(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "info-1"}, {"id": "info-2"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 0)
        query = next(query for table, method, query in calls if table == "pinterest_pins" and method == "GET")
        self.assertIn("pin_type=eq.informational", query)
        self.assertIn("created_at=gte.", query)
        self.assertNotIn("status=", query)

    def test_informational_allowance_can_be_configured_up_to_three(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "info-1"}]
            return []

        with patch.dict("os.environ", {"INFO_PIN_DAILY_LIMIT": "3"}), \
             patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 2)

    def test_commercial_daily_cap_counts_rejected_and_published_pins(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": f"pin-{index}"} for index in range(4)]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_daily_commercial_pin_budget()

        self.assertEqual(budget, 1)
        query = next(query for table, method, query in calls if table == "pinterest_pins" and method == "GET")
        self.assertIn("pin_type=eq.commercial", query)
        self.assertIn("created_at=gte.", query)
        self.assertNotIn("status=", query)

    def test_failed_topic_batch_is_retried_once_and_reused(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "approved", "score": 82,
                }]
            if table == "agent_tasks" and method == "GET" and "input->>opportunity_id" in query:
                return [{
                    "id": "failed-task-1", "status": "failed",
                    "input": {"opportunity_id": "topic-1", "production_date": "2026-12-14",
                              "daily_target": 1, "retry_count": 0},
                }]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        retry = next(
            payload for table, method, payload, query in calls
            if table == "agent_tasks" and method == "PATCH"
        )
        self.assertEqual(retry["status"], "pending")
        self.assertEqual(retry["input"]["retry_count"], 1)
        self.assertEqual(retry["input"]["requested_from"], "automatic_daily_topic_retry")
        self.assertIsNone(retry["error_message"])

    def test_topic_batch_at_retry_limit_is_not_retried_again(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "approved", "score": 82,
                }]
            if table == "agent_tasks" and method == "GET" and "input->>opportunity_id" in query:
                return [{
                    "id": "failed-task-1", "status": "failed",
                    "input": {"opportunity_id": "topic-1", "production_date": "2026-12-14",
                              "daily_target": 1, "retry_count": 1},
                }]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertFalse(any(table == "agent_tasks" and method == "PATCH"
                             for table, method, _, _ in calls))

    def test_topic_generation_queues_commercial_batch_even_when_info_allowance_is_zero(self):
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

        self.assertEqual(result["tasks_queued"], 1)
        self.assertEqual(result["production_type"], "commercial_with_non_affiliate_amazon_search")
        created = [
            payload for table, method, payload, _ in calls
            if table == "agent_tasks" and method == "POST"
        ]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["input"]["opportunity_id"], "topic-1")
        self.assertGreaterEqual(created[0]["input"]["daily_target"], 1)
        self.assertLessEqual(created[0]["input"]["daily_target"], 5)



    def test_existing_unpublished_pin_prevents_duplicate_topic_batch(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "approved", "score": 82,
                }]
            if table == "pinterest_pins" and method == "GET":
                return [{
                    "id": "existing-draft", "opportunity_id": "topic-1",
                    "status": "draft",
                }]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertFalse(any(table == "agent_tasks" and method == "POST"
                             for table, method, _, _ in calls))

    def test_informational_inventory_does_not_suppress_commercial_topic_generation(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "topic-1", "opportunity_title": "Dog Beds",
                         "niche": "pets", "status": "approved", "score": 82}]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "GET" and "pin_type=eq.commercial" in query:
                return []
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "info-1", "opportunity_id": "topic-1",
                         "status": "draft", "pin_type": "informational"}]
            if table == "pinterest_pin_analytics" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                return [{"id": "created-task"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        task = next(payload for table, method, payload, _ in calls
                    if table == "agent_tasks" and method == "POST")
        self.assertGreaterEqual(task["input"]["daily_target"], 1)

    def test_generation_only_fills_the_remaining_performance_based_inventory(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "approved", "score": 82,
                }]
            if table == "pinterest_pins" and method == "GET" and "pin_type=eq.commercial" in query:
                return []
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": "published-1", "opportunity_id": "topic-1", "status": "manual_published"},
                    {"id": "draft-1", "opportunity_id": "topic-1", "status": "draft"},
                    {"id": "draft-2", "opportunity_id": "topic-1", "status": "ready"},
                ]
            if table == "pinterest_pin_analytics" and method == "GET":
                return [{
                    "pin_id": "published-1", "period_end": "2026-12-14",
                    "metrics": {"OUTBOUND_CLICK": 3},
                }]
            return [{"id": "created-task"}] if method == "POST" else []

        with patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_daily_topic_pin_generation()

        created = [
            payload for table, method, payload, _ in calls
            if table == "agent_tasks" and method == "POST"
        ]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["input"]["daily_target"], 3)


if __name__ == "__main__":
    unittest.main()
