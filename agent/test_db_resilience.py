import io
import os
import unittest
import urllib.error
from unittest.mock import patch

import worker


class SupabaseReadRetryTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
            "SUPABASE_GET_RETRIES": "2",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_get_retries_transient_server_error_then_succeeds(self):
        calls = []
        failure = urllib.error.HTTPError(
            "https://example.supabase.co/rest/v1/agent_tasks",
            503, "Unavailable", {}, None,
        )

        def fake_urlopen(req, timeout):
            calls.append((req.get_method(), timeout))
            if len(calls) == 1:
                raise failure
            return io.BytesIO(b'[{"id":"task-1"}]')

        with patch.object(worker.urllib.request, "urlopen", side_effect=fake_urlopen), \
             patch.object(worker.time, "sleep") as sleep:
            result = worker.db("agent_tasks", "GET", None, "select=id")

        self.assertEqual(result, [{"id": "task-1"}])
        self.assertEqual(len(calls), 2)
        sleep.assert_called_once_with(1)

    def test_get_does_not_retry_non_transient_http_error(self):
        failure = urllib.error.HTTPError(
            "https://example.supabase.co/rest/v1/agent_tasks",
            400, "Bad Request", {}, io.BytesIO(
                b'{"code":"PGRST100","message":"invalid filter syntax"}'
            ),
        )
        with patch.object(worker.urllib.request, "urlopen", side_effect=failure) as urlopen, \
             patch.object(worker.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "PGRST100.*invalid filter syntax"):
                worker.db("agent_tasks", "GET")
        urlopen.assert_called_once()
        sleep.assert_not_called()

    def test_mutating_requests_are_never_replayed_after_timeout(self):
        failure = urllib.error.URLError("connection timed out")
        for method in ("POST", "PATCH"):
            with self.subTest(method=method):
                with patch.object(worker.urllib.request, "urlopen", side_effect=failure) as urlopen, \
                     patch.object(worker.time, "sleep") as sleep:
                    with self.assertRaises(urllib.error.URLError):
                        worker.db("agent_tasks", method, {"status": "pending"})
                urlopen.assert_called_once()
                sleep.assert_not_called()

    def test_retry_setting_is_bounded_to_four_total_attempts(self):
        calls = []
        failure = urllib.error.HTTPError(
            "https://example.supabase.co/rest/v1/agent_tasks",
            503, "Unavailable", {}, None,
        )

        def fail(req, timeout):
            calls.append(req.get_method())
            raise failure

        with patch.dict(os.environ, {"SUPABASE_GET_RETRIES": "99"}), \
             patch.object(worker.urllib.request, "urlopen", side_effect=fail), \
             patch.object(worker.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                worker.db("agent_tasks", "GET")
        self.assertEqual(len(calls), 4)


if __name__ == "__main__":
    unittest.main()
