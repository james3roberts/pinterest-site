import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import worker


class TaskRecoveryTests(unittest.TestCase):
    def test_stale_recovery_uses_configurable_exact_age_and_conditional_update(self):
        calls = []

        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 6, 15, 37, 0, tzinfo=timezone.utc)

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and method == "GET":
                return [{"id": "task-stale"}]
            return []

        with patch.object(worker, "datetime", FixedDateTime), \\
             patch.dict(worker.os.environ, {"STALE_TASK_MINUTES": "20"}), \\
             patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        stale_query = next(query for table, method, _, query in calls if method == "GET")
        self.assertIn("status=eq.in_progress", stale_query)
        self.assertIn("started_at=lt.2026-12-06T15%3A17%3A00%2B00%3A00", stale_query)
        update = next(
            (payload, query) for table, method, payload, query in calls
            if method == "PATCH"
        )
        self.assertEqual(update[0], {"status": "pending", "started_at": None})
        self.assertIn("id=eq.task-stale&status=eq.in_progress", update[1])

    def test_stale_recovery_enforces_five_minute_minimum(self):
        calls = []

        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 6, 15, 37, 0, tzinfo=timezone.utc)

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((method, query))
            return []

        with patch.object(worker, "datetime", FixedDateTime), \\
             patch.dict(worker.os.environ, {"STALE_TASK_MINUTES": "1"}), \\
             patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        query = next(query for method, query in calls if method == "GET")
        self.assertIn("2026-12-06T15%3A32%3A00", query)

    def test_run_once_does_not_process_task_when_conditional_claim_loses_race(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "GET":
                return [{"id": "task-raced", "task_type": "product_scout", "input": {}}]
            if method == "PATCH":
                return []
            return []

        with patch.object(worker, "db", side_effect=fake_db), \\
             patch.object(worker, "process_product_scout") as process:
            worked = worker.run_once()

        self.assertFalse(worked)
        process.assert_not_called()
        claim = next(query for table, method, _, query in calls if method == "PATCH")
        self.assertIn("id=eq.task-raced&status=eq.pending", claim)


if __name__ == "__main__":
    unittest.main()
