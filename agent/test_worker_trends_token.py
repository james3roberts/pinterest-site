import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import worker


class PinterestTrendsTokenTests(unittest.TestCase):
    def test_client_credentials_token_is_persisted_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            env_path = Path(directory) / ".env"
            env_path.write_text("SUPABASE_URL=https://example.supabase.co\n", encoding="utf-8")
            token_data = {
                "access_token": "pinc-new-token",
                "access_token_expires_at": 9999999999,
                "scope": "user_accounts:read",
            }
            with (
                patch.object(worker, "ENV_FILE", env_path),
                patch.dict(os.environ, {
                    "PINTEREST_TRENDS_ACCESS_TOKEN": "",
                    "PINTEREST_TRENDS_ACCESS_TOKEN_EXPIRES_AT": "",
                    "PINTEREST_CLIENT_ID": "app-id",
                    "PINTEREST_CLIENT_SECRET": "app-secret",
                }, clear=False),
                patch.object(worker, "request_trends_token", return_value=token_data) as request_token,
            ):
                token = worker.get_pinterest_trends_access_token()

            self.assertEqual(token, "pinc-new-token")
            request_token.assert_called_once_with(client_id="app-id", client_secret="app-secret")
            stored = env_path.read_text(encoding="utf-8")
            self.assertIn("PINTEREST_TRENDS_ACCESS_TOKEN=pinc-new-token", stored)
            self.assertIn("PINTEREST_TRENDS_GRANTED_SCOPES=user_accounts:read", stored)
            self.assertEqual(env_path.stat().st_mode & 0o777, 0o600)

    def test_restricted_app_trends_token_falls_back_to_user_oauth(self):
        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_TRENDS_ACCESS_TOKEN_EXPIRES_AT": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_ACCESS_TOKEN": "user-authorized-token",
        }, clear=False), \
             patch.object(worker, "request_trends_token", side_effect=worker.PinterestTrendsAuthError("HTTP 400")), \
             patch.object(worker, "get_pinterest_access_token", return_value="user-authorized-token"):
            self.assertEqual(worker.get_pinterest_trends_access_token(), "user-authorized-token")

    def test_unexpired_trends_token_is_reused(self):
        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "pinc-existing",
            "PINTEREST_TRENDS_ACCESS_TOKEN_EXPIRES_AT": str(time.time() + 3600),
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
        }, clear=False), patch.object(worker, "request_trends_token") as request_token:
            token = worker.get_pinterest_trends_access_token()
        self.assertEqual(token, "pinc-existing")
        request_token.assert_not_called()

    def test_publisher_refresh_persists_the_scopes_actually_granted(self):
        granted = "user_accounts:read boards:read boards:write pins:read pins:write"
        with patch.dict(os.environ, {
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_ACCESS_TOKEN_EXPIRES_AT": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_REFRESH_TOKEN": "refresh-token",
        }, clear=False), patch.object(worker, "refresh_access_token", return_value={
            "access_token": "new-access",
            "access_token_expires_at": 9999999999,
            "scope": granted,
        }), patch.object(worker, "persist_local_env") as persist:
            token = worker.get_pinterest_access_token()

        self.assertEqual(token, "new-access")
        self.assertEqual(
            persist.call_args.args[0]["PINTEREST_GRANTED_SCOPES"],
            granted,
        )

    def test_existing_oauth_token_remains_a_backward_compatible_fallback(self):
        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "",
            "PINTEREST_CLIENT_SECRET": "",
            "PINTEREST_ACCESS_TOKEN": "user-authorized-token",
        }, clear=False), patch.object(worker, "get_pinterest_access_token", return_value="pina-user-token"):
            token = worker.get_pinterest_trends_access_token()
            self.assertEqual(token, "pina-user-token")
            self.assertEqual(os.environ["PINTEREST_TRENDS_ACCESS_TOKEN"], "pina-user-token")


    def test_analytics_client_token_requests_only_pin_read_scopes_and_persists(self):
        token_data = {
            "access_token": "pinc-analytics-token",
            "access_token_expires_at": 9999999999,
            "scope": "boards:read pins:read",
        }
        with patch.dict(os.environ, {
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
        }, clear=False), \
             patch.object(worker, "request_trends_token", return_value=token_data) as request_token, \
             patch.object(worker, "persist_local_env") as persist:
            token = worker.get_pinterest_analytics_access_token()

        self.assertEqual(token, "pinc-analytics-token")
        request_token.assert_called_once_with(
            client_id="app-id", client_secret="app-secret", scopes="boards:read,pins:read"
        )
        self.assertEqual(persist.call_args.args[0]["PINTEREST_ANALYTICS_ACCESS_TOKEN"], token)
        self.assertEqual(persist.call_args.args[0]["PINTEREST_ANALYTICS_GRANTED_SCOPES"], "boards:read pins:read")

    def test_restricted_app_analytics_token_falls_back_to_user_oauth(self):
        with patch.dict(os.environ, {
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_ACCESS_TOKEN": "user-authorized-token",
        }, clear=False), \
             patch.object(worker, "request_trends_token", side_effect=worker.PinterestTrendsAuthError("HTTP 400")), \
             patch.object(worker, "get_pinterest_access_token", return_value="user-authorized-token"):
            self.assertEqual(worker.get_pinterest_analytics_access_token(), "user-authorized-token")

    def test_unexpired_analytics_token_is_reused(self):
        with patch.dict(os.environ, {
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "pinc-existing-analytics",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT": str(time.time() + 3600),
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
        }, clear=False), patch.object(worker, "request_trends_token") as request_token:
            token = worker.get_pinterest_analytics_access_token()
        self.assertEqual(token, "pinc-existing-analytics")
        request_token.assert_not_called()

    def test_analytics_token_falls_back_to_existing_user_oauth_when_app_credentials_absent(self):
        with patch.dict(os.environ, {
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT": "",
            "PINTEREST_CLIENT_ID": "",
            "PINTEREST_CLIENT_SECRET": "",
            "PINTEREST_ACCESS_TOKEN": "user-authorized-token",
        }, clear=False), patch.object(worker, "get_pinterest_access_token", return_value="pina-user-token") as fallback:
            token = worker.get_pinterest_analytics_access_token()
        self.assertEqual(token, "pina-user-token")
        fallback.assert_called_once_with()


    def test_analytics_sync_skips_token_exchange_when_no_published_pin_ids_exist(self):
        with patch.object(worker, "db", return_value=[]) as db_call, \
             patch.object(worker, "get_pinterest_analytics_access_token") as get_token:
            result = worker.sync_pinterest_pin_analytics()
        self.assertEqual(result, {"pins_checked": 0, "snapshots_saved": 0, "errors": []})
        get_token.assert_not_called()
        self.assertEqual(db_call.call_count, 1)

    def test_trending_keywords_endpoint_requires_explicit_opt_in(self):
        with patch.dict(os.environ, {"PINTEREST_TRENDS_KEYWORDS_ENABLED": ""}, clear=False):
            self.assertFalse(worker.pinterest_keyword_trends_enabled({}))
            self.assertFalse(worker.pinterest_keyword_trends_enabled({"include_keywords": False}))
            # A stale queued task cannot override the operator-level opt-in.
            self.assertFalse(worker.pinterest_keyword_trends_enabled({"include_keywords": True}))
            self.assertFalse(worker.pinterest_keyword_trends_enabled({"include_keywords": "yes"}))
        with patch.dict(os.environ, {"PINTEREST_TRENDS_KEYWORDS_ENABLED": "true"}, clear=False):
            self.assertTrue(worker.pinterest_keyword_trends_enabled({}))
            self.assertTrue(worker.pinterest_keyword_trends_enabled({"include_keywords": True}))
            self.assertFalse(worker.pinterest_keyword_trends_enabled({"include_keywords": False}))


    def test_pin_analytics_scheduler_does_not_queue_without_published_pins(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []
        with patch.dict(os.environ, {
            "PINTEREST_ACCESS_TOKEN": "", "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_REFRESH_TOKEN": "", "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pin_analytics_sync()
        self.assertEqual(writes, [])

    def test_pin_analytics_scheduler_queues_with_client_credentials_only(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-1"}]
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []

        with patch.dict(os.environ, {
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_REFRESH_TOKEN": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pin_analytics_sync()

        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0]["task_type"], "pin_analytics_sync")
        self.assertEqual(writes[0]["input"]["requested_from"], "automatic_daily_schedule")

    def test_pin_analytics_scheduler_does_not_queue_without_any_credentials(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []

        with patch.dict(os.environ, {
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": "",
            "PINTEREST_REFRESH_TOKEN": "",
            "PINTEREST_CLIENT_ID": "",
            "PINTEREST_CLIENT_SECRET": "",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pin_analytics_sync()

        self.assertEqual(writes, [])


    def test_scheduled_trends_scan_disables_restricted_keywords_by_default(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []

        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_TRENDS_KEYWORDS_ENABLED": "",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pinterest_trends_scan()

        self.assertEqual(len(writes), 1)
        self.assertFalse(writes[0]["input"]["include_keywords"])

    def test_scheduled_trends_scan_can_opt_in_to_keywords_with_environment_flag(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []

        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_TRENDS_KEYWORDS_ENABLED": "true",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pinterest_trends_scan()

        self.assertEqual(len(writes), 1)
        self.assertTrue(writes[0]["input"]["include_keywords"])


    def test_trends_scheduler_obeys_24_hour_failure_cooldown(self):
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_research_runs" and "status=eq.failed" in query:
                return [{"id": "failed-run"}]
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []
        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "existing-token",
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "",
            "PINTEREST_CLIENT_SECRET": "",
            "PINTEREST_TRENDS_KEYWORDS_ENABLED": "",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pinterest_trends_scan()
        self.assertEqual(writes, [])

    def test_trends_scheduler_retries_recent_scan_after_keyword_endpoint_error(self):
        writes = []
        latest = [{"id": "latest-run", "metrics": {
            "source_errors": [{"source": "Pinterest trending keywords", "error": "HTTP 401"}],
            "source_skips": [],
        }}]
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_research_runs" and "select=id&run_type=eq.pinterest_trends_scan" in query and "status=eq.completed" in query:
                return [{"id": "recent-run"}]
            if table == "agent_research_runs" and "select=id,metrics" in query:
                return latest
            if table == "agent_tasks" and method == "POST":
                writes.append(payload)
            return []

        with patch.dict(os.environ, {
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "app-id",
            "PINTEREST_CLIENT_SECRET": "app-secret",
            "PINTEREST_TRENDS_KEYWORDS_ENABLED": "",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            worker.ensure_scheduled_pinterest_trends_scan()

        self.assertEqual(len(writes), 1)
        self.assertFalse(writes[0]["input"]["include_keywords"])


if __name__ == "__main__":
    unittest.main()
