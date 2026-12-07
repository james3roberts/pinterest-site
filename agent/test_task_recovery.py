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

        with patch.object(worker, "datetime", FixedDateTime), \
             patch.dict(worker.os.environ, {"STALE_TASK_MINUTES": "20"}), \
             patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        stale_query = next(query for table, method, _, query in calls if method == "GET")
        self.assertIn("status=eq.in_progress", stale_query)
        self.assertIn("started_at=lt.2026-12-06T15:17:00%2B00:00", stale_query)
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

        with patch.object(worker, "datetime", FixedDateTime), \
             patch.dict(worker.os.environ, {"STALE_TASK_MINUTES": "1"}), \
             patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        query = next(query for method, query in calls if method == "GET")
        self.assertIn("2026-12-06T15:32:00", query)


    def test_stale_queued_pin_publish_task_is_safe_to_resume(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and method == "GET":
                return [{"id": "task-pin", "task_type": "pin_publish", "input": {"pin_id": "pin-1"}}]
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-1", "status": "queued", "pinterest_pin_id": None}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        task_update = next(call for call in calls if call[0] == "agent_tasks" and call[1] == "PATCH")
        self.assertEqual(task_update[2], {"status": "pending", "started_at": None})
        self.assertIn("status=eq.in_progress", task_update[3])
        self.assertFalse(any(call[0] == "pinterest_pins" and call[1] == "PATCH" for call in calls))

    def test_stale_publishing_pin_is_marked_unknown_and_never_requeued(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and method == "GET":
                return [{"id": "task-pin", "task_type": "pin_publish", "input": {"pin_id": "pin-1"}}]
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-1", "status": "publishing", "pinterest_pin_id": None}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        pin_update = next(call for call in calls if call[0] == "pinterest_pins" and call[1] == "PATCH")
        self.assertEqual(pin_update[2]["status"], "publish_unknown")
        task_update = next(call for call in calls if call[0] == "agent_tasks" and call[1] == "PATCH")
        self.assertEqual(task_update[2]["status"], "failed")
        self.assertNotEqual(task_update[2]["status"], "pending")

    def test_stale_task_for_already_published_pin_is_reconciled_completed(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_tasks" and method == "GET":
                return [{"id": "task-pin", "task_type": "pin_publish", "input": {"pin_id": "pin-1"}}]
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-1", "status": "published", "pinterest_pin_id": "123456"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            worker.recover_stale_tasks()

        task_update = next(call for call in calls if call[0] == "agent_tasks" and call[1] == "PATCH")
        self.assertEqual(task_update[2]["status"], "completed")
        self.assertFalse(any(call[0] == "pinterest_pins" and call[1] == "PATCH" for call in calls))


    def test_run_once_dispatches_approved_pin_publish_task(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "GET":
                return [{"id": "task-publish", "task_type": "pin_publish", "input": {"pin_id": "pin-1"}}]
            if method == "PATCH":
                return [{"id": "task-publish"}]
            return []

        with (
            patch.dict(worker.os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}, clear=False),
            patch.object(worker, "db", side_effect=fake_db),
            patch.object(worker, "process_pin_publish") as publish,
        ):
            worked = worker.run_once()

        self.assertTrue(worked)
        publish.assert_called_once_with({"id": "task-publish", "task_type": "pin_publish", "input": {"pin_id": "pin-1"}})


    def test_pin_publish_tasks_remain_queued_until_credentials_are_configured(self):
        queries = []

        def fake_db(table, method="GET", payload=None, query=""):
            queries.append(query)
            return []

        with (
            patch.dict(worker.os.environ, {
                "PINTEREST_ACCESS_TOKEN": "",
                "PINTEREST_CLIENT_ID": "",
                "PINTEREST_CLIENT_SECRET": "",
                "PINTEREST_REFRESH_TOKEN": "",
            }, clear=False),
            patch.object(worker, "db", side_effect=fake_db),
            patch.object(worker, "process_pin_publish") as publish,
        ):
            worked = worker.run_once()

        self.assertFalse(worked)
        self.assertTrue(queries)
        self.assertNotIn("pin_publish", queries[0])
        publish.assert_not_called()

    def test_run_once_does_not_process_task_when_conditional_claim_loses_race(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if method == "GET":
                return [{"id": "task-raced", "task_type": "product_scout", "input": {}}]
            if method == "PATCH":
                return []
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "process_product_scout") as process:
            worked = worker.run_once()

        self.assertFalse(worked)
        process.assert_not_called()
        claim = next(query for table, method, _, query in calls if method == "PATCH")
        self.assertIn("id=eq.task-raced&status=eq.pending", claim)


if __name__ == "__main__":
    unittest.main()
