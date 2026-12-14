import unittest
from unittest.mock import patch

import worker
from content_pipeline import build_daily_topic_pin_drafts
from daily_topic_strategy import choose_active_topics, allocate_daily_targets, weekly_informational_capacity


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
        self.assertEqual(by_id["new"]["daily_target"], 3)
        self.assertNotIn("stale", by_id)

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


class WeeklyInformationalRatioTests(unittest.TestCase):
    def test_default_ratio_allows_one_info_pin_per_ten_commercial_pins(self):
        self.assertEqual(weekly_informational_capacity(10, 0), 1)
        self.assertEqual(weekly_informational_capacity(9, 0), 0)

    def test_ratio_can_be_set_to_one_per_five(self):
        self.assertEqual(weekly_informational_capacity(10, 0, ratio=5), 2)

    def test_existing_and_reserved_info_pins_consume_allowance(self):
        self.assertEqual(weekly_informational_capacity(30, 1, ratio=10, reserved=1), 1)

    def test_calendar_does_not_schedule_info_without_ten_recent_commercial_pins(self):
        with patch.object(worker, "db", side_effect=lambda table, method="GET", payload=None, query="": (
            [{"id": "info-1", "pin_type": "informational", "created_at": "2026-12-14"}]
            if table == "pinterest_pins" and "planned_publish_date=is.null" in query
            else [{"id": f"commercial-{i}"} for i in range(9)]
            if table == "pinterest_pins" and "pin_type=eq.commercial" in query
            else []
        )), patch.object(worker, "build_daily_assignments", return_value=[]) as planner:
            worker.ensure_daily_pin_plan()
        self.assertEqual(planner.call_args.kwargs["informational_per_day"], 0)

    def test_calendar_allows_one_info_pin_after_ten_commercial_pins(self):
        with patch.object(worker, "db", side_effect=lambda table, method="GET", payload=None, query="": (
            [{"id": "info-1", "pin_type": "informational", "created_at": "2026-12-14"}]
            if table == "pinterest_pins" and "planned_publish_date=is.null" in query
            else [{"id": f"commercial-{i}"} for i in range(10)]
            if table == "pinterest_pins" and "pin_type=eq.commercial" in query
            else []
        )), patch.object(worker, "build_daily_assignments", return_value=[]) as planner:
            worker.ensure_daily_pin_plan()
        self.assertEqual(planner.call_args.kwargs["informational_per_day"], 1)

class DailyTopicBudgetTests(unittest.TestCase):
    def test_daily_budget_is_allocated_in_rank_order_without_exceeding_capacity(self):
        active = [
            {"id": "best", "daily_target": 5},
            {"id": "next", "daily_target": 4},
            {"id": "third", "daily_target": 3},
        ]
        selected = allocate_daily_targets(active, 2)
        self.assertEqual([(row["id"], row["daily_target"]) for row in selected], [("best", 1), ("next", 1)])

    def test_daily_budget_can_spread_slots_across_topics_when_requested(self):
        active = [
            {"id": "best", "daily_target": 1},
            {"id": "next", "daily_target": 3},
        ]
        selected = allocate_daily_targets(active, 2)
        self.assertEqual([(row["id"], row["daily_target"]) for row in selected], [("best", 1), ("next", 1)])

    def test_empty_budget_queues_nothing(self):
        self.assertEqual(allocate_daily_targets([{"id": "best", "daily_target": 3}], 0), [])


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
            if table == "pinterest_pins" and method == "GET" and "select=id,pin_type" in query:
                return [{"id": f"commercial-{i}", "pin_type": "commercial"} for i in range(10)]
            if table in {"pinterest_pins", "pinterest_pin_analytics"} and method == "GET":
                return []
            if method == "POST":
                return [{"id": "created-task"}]
            return [{"id": "updated"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db):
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
        self.assertEqual(task["input"]["daily_target"], 1)
        self.assertEqual(task["input"]["opportunity_id"], "topic-1")


if __name__ == "__main__":
    unittest.main()
