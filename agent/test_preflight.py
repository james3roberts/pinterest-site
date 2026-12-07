import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import preflight


class StoragePreflightTests(unittest.TestCase):
    def test_publisher_config_status_does_not_require_or_reveal_credentials(self):
        with patch.dict("os.environ", {"PINTEREST_ACCESS_TOKEN": ""}, clear=False):
            self.assertIn("not configured", preflight.pinterest_publisher_config_status())

    def test_publisher_config_is_not_mistaken_for_verified_access(self):
        with patch.dict("os.environ", {"PINTEREST_ACCESS_TOKEN": "secret-test-value"}, clear=False):
            status = preflight.pinterest_publisher_config_status()
        self.assertIn("automatic refresh is not configured", status)
        self.assertNotIn("secret-test-value", status)


    def test_publisher_reports_refresh_ready_without_exposing_secrets(self):
        with patch.dict("os.environ", {
            "PINTEREST_ACCESS_TOKEN": "access-secret",
            "PINTEREST_CLIENT_ID": "client-id",
            "PINTEREST_CLIENT_SECRET": "client-secret",
            "PINTEREST_REFRESH_TOKEN": "refresh-secret",
        }, clear=False):
            status = preflight.pinterest_publisher_config_status()
        self.assertIn("OAuth refresh configured", status)
        self.assertNotIn("client-secret", status)
        self.assertNotIn("refresh-secret", status)

    def test_pinterest_publish_migration_is_single_complete_definition(self):
        migration = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "202612060009_pinterest_publish_queue.sql"
        sql = migration.read_text(encoding="utf-8")
        self.assertEqual(sql.count("CREATE OR REPLACE FUNCTION public.admin_queue_pin_publish"), 1)
        self.assertEqual(sql.count("CREATE OR REPLACE FUNCTION public.admin_resolve_pin_publish_unknown"), 1)
        self.assertEqual(sql.count("$"), 4)
        self.assertIn("p_image_url !~* '^https://[^[:space:]]+
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "sb_secret_test"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/storage/v1/bucket/jrc-pins", request.full_url)
        self.assertEqual(request.get_header("Apikey"), "sb_secret_test")
        self.assertIsNone(request.get_header("Authorization"))

    def test_legacy_key_uses_authorization_header(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "legacy-jwt"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer legacy-jwt")


if __name__ == "__main__":
    unittest.main()
", sql)
        self.assertIn("p_destination_url !~* '^https://[^[:space:]]+
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "sb_secret_test"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/storage/v1/bucket/jrc-pins", request.full_url)
        self.assertEqual(request.get_header("Apikey"), "sb_secret_test")
        self.assertIsNone(request.get_header("Authorization"))

    def test_legacy_key_uses_authorization_header(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "legacy-jwt"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer legacy-jwt")


if __name__ == "__main__":
    unittest.main()
", sql)
        self.assertIn("status = 'queued'", sql)
        self.assertIn("task_type, status, input, requested_by, approved_by, approved_at", sql)
        self.assertNotIn(" THEN\\n    RAISE EXCEPTION 'Pin image", sql)
    def test_storage_bucket_check_uses_read_only_get(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "sb_secret_test"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/storage/v1/bucket/jrc-pins", request.full_url)
        self.assertEqual(request.get_header("Apikey"), "sb_secret_test")
        self.assertIsNone(request.get_header("Authorization"))

    def test_legacy_key_uses_authorization_header(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "legacy-jwt"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer legacy-jwt")


if __name__ == "__main__":
    unittest.main()
