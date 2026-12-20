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

    def test_market_scan_does_not_create_product_scout_queue_by_default(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(worker, "db") as db:
            worker.queue_automatic_product_scout(
                "opportunity-1", "run-1", 99, "Google Trends RSS"
            )
        db.assert_not_called()

    def test_google_trends_traffic_history_is_preserved_across_daily_scans(self):
        first = worker.merge_evidence_metadata(
            {}, {"record_type": "google_trending_topic", "approx_traffic": 1000},
            "2026-12-18T12:00:00+00:00", "Google Trends RSS",
        )
        second = worker.merge_evidence_metadata(
            first, {"record_type": "google_trending_topic", "approx_traffic": 2500},
            "2026-12-19T12:00:00+00:00", "Google Trends RSS",
        )
        self.assertEqual(second["approx_traffic"], 2500)
        self.assertEqual(second["time_series"], {
            "2026-12-18T12:00:00+00:00": 1000.0,
            "2026-12-19T12:00:00+00:00": 2500.0,
        })

    def test_google_trends_rss_reads_approximate_traffic_metadata(self):
        xml = (
            '<rss xmlns:ht="https://trends.google.com/trendingsearches/daily">'
            '<channel><item><title>toothpaste</title>'
            '<link>https://trends.google.com/trending/toothpaste</link>'
            '<description>Example trend</description>'
            '<ht:approx_traffic>20K+</ht:approx_traffic>'
            '</item></channel></rss>'
        )
        with patch.object(worker, "request", return_value=xml):
            rows = worker.collect_google_trends()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["metadata"]["record_type"], "google_trending_topic")
        self.assertEqual(rows[0]["metadata"]["approx_traffic"], 20_000)
        self.assertIn("not category search volume", rows[0]["metadata"]["evidence_limit"])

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
