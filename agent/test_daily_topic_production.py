import unittest
from unittest.mock import patch

import worker
from content_pipeline import build_daily_topic_pin_drafts
from daily_topic_strategy import choose_active_topics


class DailyTopicStrategyTests(unittest.TestCase):
    def test_click_and_save_performance_increases_daily_output(self):
        opportunities = [
            {"id": "strong", "opportunity_title": "Dog beds", "niche": "pets", "score": 80, "status": "approved"},
            {"id": "new", "opportunity_title": "Lunch bags", "niche": "bags", "score": 70, "status": "discovered"},
            {"id": "stale", "opportunity_title": "Old lamps", "niche": "home", "score": 95, "status": "approved"},
        ]
        pins = [
            {"id": "pin-strong", "opportunity_id": "strong"},
            {"id": "pin-stale", "opportunity_id": "stale"},
        ]
        analytics = [
            {"pin_id": "pin-strong", "metrics": {"all": {"summary_metrics": {
                "IMPRESSION": 900, "SAVE": 14, "OUTBOUND_CLICK": 3, "PIN_CLICK": 12,
            }}}},
            {"pin_id": "pin-stale", "metrics": {"all": {"summary_metrics": {
                "IMPRESSION": 1800, "SAVE": 0, "OUTBOUND_CLICK": 0,
            }}}},
        ]
        selected = choose_active_topics(opportunities, pins, analytics)
        by_id = {row["id"]: row for row in selected}
        self.assertEqual(by_id["strong"]["daily_target"], 5)
        self.assertEqual(by_id["new"]["daily_target"], 1)
        self.assertIn("stale", by_id)
        self.assertEqual(by_id["stale"]["daily_target"], 1)
        self.assertEqual(by_id["stale"]["engagement_status"], "low_engagement_retest")
        self.assertLess(by_id["stale"]["combined_score"], by_id["stale"]["base_score"])

    def test_daily_pin_drafts_rotate_and_exclude_existing_titles(self):
        first = build_daily_topic_pin_drafts(
            "Dog beds for older dogs",
            related_searches=["orthopedic dog beds", "washable dog beds", "large dog beds"],
            max_drafts=3,
            production_date="2026-12-13",
        )
        self.assertEqual(len(first), 3)
        self.assertEqual(len({row["title"] for row in first}), 3)
        self.assertTrue(all(row["pin_type"] == "informational" for row in first))
        self.assertTrue(all(row["destination_url"] is None for row in first))
        second = build_daily_topic_pin_drafts(
            "Dog beds for older dogs",
            related_searches=["orthopedic dog beds", "washable dog beds", "large dog beds"],
            max_drafts=3,
            production_date="2026-12-14",
            exclude_titles={row["title"] for row in first},
        )
        self.assertEqual(len(second), 3)
        self.assertFalse({row["title"] for row in first} & {row["title"] for row in second})


class DailyTopicSchedulerTests(unittest.TestCase):
    def test_scheduler_selects_and_queues_a_discovered_topic_without_user_approval(self):
        calls = []
        opportunity = {
            "id": "topic-1", "opportunity_title": "Dog beds for older dogs",
            "niche": "pets", "status": "discovered", "score": 88,
        }

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [opportunity]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "GET" and "created_at=gte." in query:
                return [
                    {"id": f"commercial-{index}", "pin_type": "commercial"}
                    for index in range(4)
                ]
            if table in {"pinterest_pins", "pinterest_pin_analytics"} and method == "GET":
                return []
            if method == "POST":
                return [{"id": "created-task"}]
            return [{"id": "updated"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["active_topics"], 1)
        self.assertEqual(result["tasks_queued"], 1)
        self.assertTrue(any(
            table == "agent_opportunities" and method == "PATCH"
            and payload.get("status") == "approved"
            for table, method, payload, _ in calls
        ))
        task = next(payload for table, method, payload, _ in calls
                    if table == "agent_tasks" and method == "POST")
        self.assertEqual(task["task_type"], "topic_pin_drafts")
        self.assertEqual(task["input"]["daily_target"], 2)
        self.assertEqual(task["input"]["opportunity_id"], "topic-1")


    def test_scheduler_can_fill_ten_pin_board_target(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "topic-wide", "opportunity_title": "Pet travel carriers",
                    "niche": "pets", "status": "approved", "score": 90,
                }]
            if table == "agent_tasks" and method == "GET":
                return []
            if table in {"pinterest_pins", "pinterest_pin_analytics"} and method == "GET":
                return []
            if method == "POST":
                return [{"id": "created-task"}]
            return [{"id": "updated"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={
                 "board_name": "Pet Travel Carriers", "daily_target": 10
             }), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=10), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=40):
            worker.ensure_daily_topic_pin_generation()

        task = next(
            payload for table, method, payload, _ in calls
            if table == "agent_tasks" and method == "POST"
        )
        self.assertEqual(task["input"]["daily_target"], 10)


    def test_scheduler_loads_broad_market_inventory_not_only_top_one_hundred(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_daily_topic_pin_generation()

        opportunity_query = next(
            query for table, method, _, query in calls
            if table == "agent_opportunities" and method == "GET"
        )
        self.assertIn("limit=1000", opportunity_query)
        self.assertEqual(result["topics_considered"], 0)


    def test_fading_markets_are_not_queued_for_new_pin_production(self):
        calls = []
        opportunity = {
            "id": "fading-topic", "opportunity_title": "Old trend product",
            "niche": "home", "status": "approved", "score": 90,
            "last_seen_at": "2026-12-19T00:00:00+00:00",
            "score_explanation": {
                "trend_direction": "declining", "trend_series_points": 8,
                "trend_acceleration": "decelerating",
            },
        }

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [opportunity]
            if table == "agent_tasks" and method == "GET":
                return []
            if table in {"pinterest_pins", "pinterest_pin_analytics"} and method == "GET":
                return []
            return [{"id": "updated"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_board_setting", return_value={
                 "board_name": "Old Trend Product", "daily_target": 2
             }), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=40):
            result = worker.ensure_daily_topic_pin_generation()

        self.assertEqual(result["tasks_queued"], 0)
        self.assertFalse(any(table == "agent_tasks" and method == "POST" for table, method, _, _ in calls))


if __name__ == "__main__":
    unittest.main()
