import os
import unittest
from unittest.mock import patch

import worker


class ScheduledMarketScanTests(unittest.TestCase):
    def run_scheduler(self, responses):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "POST":
                return [{"id": "queued-task"}]
            return responses.get((table, query), [])

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        return calls

    def test_completed_scan_suppresses_new_daily_scan(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and "status=eq.completed" in query:
                return [{"id": "done"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_recent_failure_obeys_retry_cooldown(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and "status=eq.failed" in query:
                return [{"id": "failed"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_pending_scan_prevents_duplicate(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and "status=in.(pending,in_progress)" in query:
                return [{"id": "pending"}]
            return []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))

    def test_queues_scan_when_no_recent_success_failure_or_pending_task(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            return [{"id": "new-task"}] if method == "POST" else []

        with patch.dict(os.environ, {"AUTO_SCAN_INTERVAL_HOURS": "24"}):
            with patch.object(worker, "db", side_effect=fake_db):
                worker.ensure_scheduled_market_scan()
        queued = [payload for table, method, payload, _ in calls if table == "agent_tasks" and method == "POST"]
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["task_type"], "market_scan")
        self.assertEqual(queued[0]["input"]["requested_from"], "automatic_daily_schedule")


if __name__ == "__main__":
    unittest.main()
