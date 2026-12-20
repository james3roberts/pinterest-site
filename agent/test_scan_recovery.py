import unittest
from unittest.mock import patch

import worker


class ScanRecoveryTests(unittest.TestCase):
    def test_interrupted_scan_reuses_its_run_and_resets_failure_state(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and method == "GET":
                return [{"id": "run-existing"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            run = worker.get_or_create_research_run(
                {"id": "task-retry"}, "market_scan", 2
            )

        self.assertEqual(run, {"id": "run-existing"})
        self.assertFalse(any(
            table == "agent_research_runs" and method == "POST"
            for table, method, _, _ in calls
        ))
        update = next(
            payload for table, method, payload, _ in calls
            if table == "agent_research_runs" and method == "PATCH"
        )
        self.assertEqual(update["status"], "running")
        self.assertIsNone(update["completed_at"])
        self.assertIsNone(update["error_message"])
        self.assertEqual(update["metrics"]["task_id"], "task-retry")

    def test_first_scan_attempt_creates_run_with_task_identity(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and method == "GET":
                return []
            if table == "agent_research_runs" and method == "POST":
                return [{"id": "run-new"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            run = worker.get_or_create_research_run(
                {"id": "task-new"}, "pinterest_trends_scan", 1
            )

        self.assertEqual(run, {"id": "run-new"})
        inserted = next(
            payload for table, method, payload, _ in calls
            if table == "agent_research_runs" and method == "POST"
        )
        self.assertEqual(inserted["metrics"]["task_id"], "task-new")
        self.assertEqual(inserted["run_type"], "pinterest_trends_scan")

    def test_research_signal_is_updated_not_inserted_on_scan_retry(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return []
            if table == "agent_opportunities" and method == "POST":
                return [{"id": "opportunity-created"}]
            if table == "agent_research_items" and method == "GET":
                return [{"id": "signal-existing"}]
            return []

        signal = {
            "title": "insulated lunch bags",
            "source": "Google Trends RSS",
            "url": "https://trends.google.com/trending",
            "summary": "Updated discovery summary",
        }
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "queue_automatic_product_scout"):
            worker.upsert_opportunity(signal, "run-existing")

        self.assertTrue(any(
            table == "agent_research_items" and method == "PATCH"
            and query == "id=eq.signal-existing"
            for table, method, _, query in calls
        ))
        self.assertFalse(any(
            table == "agent_research_items" and method == "POST"
            for table, method, _, _ in calls
        ))


if __name__ == "__main__":
    unittest.main()
