import os
import unittest
from unittest.mock import patch

import worker


class ScheduledPinterestDiscoveryTests(unittest.TestCase):
    def run_scheduler(self, responses):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "POST":
                return [{"id": "queued-task"}]
            return responses.get((table, query), [])

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24", "PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pinterest_trends_scan()
        return calls

    def test_does_not_queue_without_pinterest_credentials(self):
        calls = []
        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}, clear=True):
            with patch.object(worker, "db", side_effect=lambda *args, **kwargs: calls.append(args) or []):
                worker.ensure_scheduled_pinterest_trends_scan()
        self.assertEqual(calls, [])

    def test_completed_scan_suppresses_new_daily_scan(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and "status=eq.completed" in query:
                return [{"id": "done"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24", "PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pinterest_trends_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_recent_failure_obeys_retry_cooldown(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and "status=eq.failed" in query:
                return [{"id": "failed"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24", "PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pinterest_trends_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_pending_scan_prevents_duplicate(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins":
                return [{"id": "published-pin"}]
            if table == "agent_tasks" and "status=in.(pending,in_progress)" in query:
                return [{"id": "pending"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24", "PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pinterest_trends_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_queues_scan_when_no_recent_success_failure_or_pending_task(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            return [{"id": "new-task"}] if method == "POST" else []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24", "PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pinterest_trends_scan()
        queued = [payload for table, method, payload, _ in calls if table == "agent_tasks" and method == "POST"]
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["task_type"], "pinterest_trends_scan")
        self.assertEqual(queued[0]["input"]["requested_from"], "automatic_pinterest_discovery")



class ScheduledFreeMarketDiscoveryTests(unittest.TestCase):
    def test_queues_daily_free_market_scan_without_pinterest_credentials(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            return [{"id": "queued"}] if method == "POST" else []

        with patch.dict(os.environ, {}, clear=True):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()

        queued = [payload for table, method, payload, _ in calls
                  if table == "agent_tasks" and method == "POST"]
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["task_type"], "market_scan")
        self.assertEqual(queued[0]["input"]["requested_from"], "automatic_free_market_discovery")

    def test_recent_success_prevents_another_free_market_scan(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and "status=eq.completed" in query:
                return [{"id": "recent-run"}]
            return []

        with patch.dict(os.environ, {"AUTO_FREE_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_pending_free_market_scan_prevents_duplicate(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins":
                return [{"id": "published-pin"}]
            if table == "agent_tasks" and "status=in.(pending,in_progress)" in query:
                return [{"id": "pending"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_market_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))


class ScheduledPinterestAnalyticsTests(unittest.TestCase):
    def run_analytics_scheduler(self, responses):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "POST":
                return [{"id": "queued-analytics"}]
            if table == "pinterest_pins":
                return [{"id": "published-pin"}]
            return responses.get((table, query), [])

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pin_analytics_sync()
        return calls

    def test_does_not_queue_without_pinterest_credentials(self):
        calls = []
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(worker, "db", side_effect=lambda *args, **kwargs: calls.append(args) or []):
                worker.ensure_scheduled_pin_analytics_sync()
        self.assertEqual(calls, [])

    def test_recent_failed_sync_obeys_24_hour_retry_cooldown(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins":
                return [{"id": "published-pin"}]
            if table == "agent_tasks" and "status=eq.failed" in query:
                return [{"id": "failed-sync"}]
            return []

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pin_analytics_sync()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_completed_sync_suppresses_another_daily_sync(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins":
                return [{"id": "published-pin"}]
            if table == "agent_tasks" and "status=eq.completed" in query:
                return [{"id": "completed-sync"}]
            return []

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pin_analytics_sync()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_pending_sync_prevents_duplicate(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and "status=in.(pending,in_progress)" in query:
                return [{"id": "pending-sync"}]
            return []

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_pin_analytics_sync()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_does_not_queue_when_no_recently_published_pins_have_ids(self):
        calls = []
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch.object(worker, "db", side_effect=lambda *args, **kwargs: calls.append(args) or []):
                worker.ensure_scheduled_pin_analytics_sync()
        self.assertFalse(any(len(call) > 1 and call[1] == "POST" for call in calls))

    def test_queues_daily_sync_when_no_recent_success_failure_or_pending_task(self):
        calls = self.run_analytics_scheduler({})
        queued = [payload for table, method, payload, _ in calls if table == "agent_tasks" and method == "POST"]
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["task_type"], "pin_analytics_sync")
        self.assertEqual(queued[0]["input"]["requested_from"], "automatic_daily_schedule")


if __name__ == "__main__":
    unittest.main()
