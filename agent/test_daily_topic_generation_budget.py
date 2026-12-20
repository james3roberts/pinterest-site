import unittest
from unittest.mock import patch

import worker


class InformationalPinBudgetTests(unittest.TestCase):
    def test_informational_allowance_is_forty_per_local_day_by_default(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": f"info-{index}"} for index in range(40)]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=1):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 0)
        query = next(query for table, method, query in calls if table == "pinterest_pins" and method == "GET")
        self.assertIn("pin_type=eq.informational", query)
        self.assertIn("created_at=gte.", query)
        self.assertNotIn("status=", query)

    def test_informational_allowance_can_be_configured_up_to_one_hundred(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "info-1"}]
            return []

        with patch.dict("os.environ", {"INFO_PIN_DAILY_LIMIT": "100"}), \
             patch.object(worker, "db", side_effect=fake_db):
            budget = worker.remaining_informational_pin_budget()

        self.assertEqual(budget, 99)

    def test_commercial_daily_cap_counts_rejected_and_published_pins(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": f"pin-{index}"} for index in range(4)]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2):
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

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2):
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

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertFalse(any(table == "agent_tasks" and method == "PATCH"
                             for table, method, _, _ in calls))

    def test_topic_generation_does_not_queue_when_info_allowance_is_zero(self):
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

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=0):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertEqual(result["reason"], "The daily informational Pin capacity has been reached.")
        self.assertFalse(any(table == "agent_tasks" and method == "POST" for table, method, _, _ in calls))



    def test_existing_unpublished_pin_inventory_can_fill_remaining_board_target(self):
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
                    "status": "draft", "pin_type": "informational",
                }]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=1):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        self.assertTrue(any(table == "agent_tasks" and method == "POST"
                            for table, method, _, _ in calls))

    def test_existing_informational_inventory_only_queues_remaining_board_capacity(self):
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

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=1):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        self.assertTrue(any(table == "agent_tasks" and method == "POST"
                            for table, method, _, _ in calls))


    def test_completed_topic_batch_is_requeued_to_fill_remaining_board_target(self):
        calls = []
        pin_rows = [
            {"id": "published-1", "opportunity_id": "topic-1", "status": "manual_published", "pin_type": "informational"},
            {"id": "draft-1", "opportunity_id": "topic-1", "status": "draft", "pin_type": "informational"},
            {"id": "draft-2", "opportunity_id": "topic-1", "status": "ready", "pin_type": "informational"},
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "topic-1", "opportunity_title": "Dog Beds",
                         "niche": "pets", "status": "approved", "score": 82}]
            if table == "agent_tasks" and method == "GET":
                if "input->>opportunity_id" in query:
                    return [{"id": "completed-topic-task", "status": "completed",
                             "input": {"opportunity_id": "topic-1", "production_date": "2026-12-19",
                                       "daily_target": 2, "retry_count": 0, "batch_number": 0},
                             "result": {"pin_drafts_created": 2}}]
                return []
            if table == "pinterest_pins" and method == "GET":
                return pin_rows
            if table == "pinterest_pin_analytics" and method == "GET":
                return [{"pin_id": "published-1", "period_end": "2026-12-19",
                         "metrics": {"OUTBOUND_CLICK": 3}}]
            if table == "agent_tasks" and method == "PATCH":
                return [{"id": "completed-topic-task"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 5}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=3), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=10), \
             patch.object(worker, "choose_active_topics", return_value=[{
                 "id": "topic-1", "topic": "Dog Beds", "niche": "pets",
                 "status": "approved", "market_stage": "new watch", "performance": {},
             }]):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        update = next(payload for table, method, payload, query in calls
                      if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(update["status"], "pending")
        self.assertEqual(update["input"]["daily_target"], 3)
        self.assertEqual(update["input"]["batch_number"], 1)
        self.assertEqual(update["input"]["requested_from"], "automatic_daily_topic_replenishment")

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
                    {"id": "published-1", "opportunity_id": "topic-1", "status": "manual_published", "pin_type": "informational"},
                    {"id": "draft-1", "opportunity_id": "topic-1", "status": "draft", "pin_type": "informational"},
                    {"id": "draft-2", "opportunity_id": "topic-1", "status": "ready", "pin_type": "informational"},
                ]
            if table == "pinterest_pin_analytics" and method == "GET":
                return [{
                    "pin_id": "published-1", "period_end": "2026-12-14",
                    "metrics": {"OUTBOUND_CLICK": 3},
                }]
            return [{"id": "created-task"}] if method == "POST" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 5}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=3):
            worker.ensure_daily_topic_pin_generation()

        created = [
            payload for table, method, payload, _ in calls
            if table == "agent_tasks" and method == "POST"
        ]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["input"]["daily_target"], 3)


if __name__ == "__main__":
    unittest.main()


class TopicInventoryCapTests(unittest.TestCase):
    def test_topic_cap_defaults_to_twenty_five(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(worker.topic_pin_limit(), 25)
            self.assertEqual(worker.remaining_topic_pin_capacity(0), 25)

    def test_topic_cap_can_be_increased_but_never_above_one_hundred(self):
        with patch.dict("os.environ", {"JRC_TOPIC_PIN_LIMIT": "75"}, clear=True):
            self.assertEqual(worker.topic_pin_limit(), 75)
            self.assertEqual(worker.remaining_topic_pin_capacity(25), 50)
        with patch.dict("os.environ", {"JRC_TOPIC_PIN_LIMIT": "500"}, clear=True):
            self.assertEqual(worker.topic_pin_limit(), 100)

    def test_topic_at_cap_has_no_remaining_capacity(self):
        with patch.dict("os.environ", {"JRC_TOPIC_PIN_LIMIT": "25"}, clear=True):
            self.assertEqual(worker.remaining_topic_pin_capacity(25), 0)
            self.assertEqual(worker.remaining_topic_pin_capacity(30), 0)

    def test_scheduler_skips_capped_topic_and_queues_the_next_market(self):
        calls = []
        opportunities = [
            {"id": "topic-1", "opportunity_title": "Walking shoes", "niche": "footwear", "status": "approved", "score": 90},
            {"id": "topic-2", "opportunity_title": "Dog beds", "niche": "pets", "status": "approved", "score": 80},
        ]
        pin_inventory = (
            [{"id": f"shoe-{i}", "opportunity_id": "topic-1", "pin_type": "informational", "agent_generated": True} for i in range(25)]
            + [{"id": f"dog-{i}", "opportunity_id": "topic-2", "pin_type": "informational", "agent_generated": True} for i in range(24)]
        )

        def fake_db_all(table, query="", max_rows=1000):
            if table == "agent_opportunities": return opportunities
            if table == "pinterest_pins": return pin_inventory
            if table == "pinterest_pin_analytics": return []
            return []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and method == "GET": return []
            if table == "agent_tasks" and method == "POST": return [{"id": "new-task"}]
            return [{"id": "ok"}]

        active = [
            {"id": "topic-1", "topic": "Walking shoes", "niche": "footwear", "status": "approved", "market_stage": "new watch", "performance": {}},
            {"id": "topic-2", "topic": "Dog beds", "niche": "pets", "status": "approved", "market_stage": "new watch", "performance": {}},
        ]
        with patch.object(worker, "db_all", side_effect=fake_db_all), \\
             patch.object(worker, "db", side_effect=fake_db), \\
             patch.object(worker, "choose_active_topics", return_value=active), \\
             patch.object(worker, "topic_pin_limit", return_value=25), \\
             patch.object(worker, "remaining_informational_pin_budget", return_value=10), \\
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Topic Board", "daily_target": 10}), \\
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=10):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 1)
        queued = next(payload for table, method, payload, query in calls if table == "agent_tasks" and method == "POST")
        self.assertEqual(queued["input"]["opportunity_id"], "topic-2")
        self.assertEqual(queued["input"]["daily_target"], 1)
