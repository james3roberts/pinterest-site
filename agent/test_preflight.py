import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import preflight


class StoragePreflightTests(unittest.TestCase):
    def test_invalid_pinterest_access_tier_is_rejected(self):
        with patch.dict("os.environ", {"PINTEREST_ACCESS_TIER": "maybe"}, clear=False):
            status = preflight.pinterest_publisher_config_status()
        self.assertIn("invalid access tier", status)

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
        self.assertEqual(sql.count("$$"), 4)
        self.assertIn("IF p_image_url IS NULL OR p_image_url !~* '^https://[^[:space:]]+$' THEN", sql)
        self.assertIn("IF p_destination_url IS NULL OR p_destination_url !~* '^https://[^[:space:]]+$' THEN", sql)
        self.assertIn("status = 'queued'", sql)
        self.assertIn("publish_environment TEXT", sql)
        self.assertIn("publish_access_tier TEXT NOT NULL DEFAULT 'trial'", sql)
        self.assertIn("task_type, status, input, requested_by, approved_by, approved_at", sql)


    def test_preflight_declares_existing_base_schema_prerequisite(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(preflight.BASE_SCHEMA_MIGRATION, "202611010001_initial_schema.sql")
        self.assertTrue((root / "supabase" / "migrations" / preflight.BASE_SCHEMA_MIGRATION).is_file())
        setup = (root / "supabase" / "setup_all.sql").read_text(encoding="utf-8")
        self.assertIn(preflight.BASE_SCHEMA_MIGRATION, setup.splitlines()[3])

    def test_preflight_requires_current_board_and_capacity_migrations(self):
        required = set(preflight.REQUIRED_MIGRATIONS)
        self.assertIn("202612190001_expand_informational_pin_capacity.sql", required)
        self.assertIn("202612190002_agent_board_registry.sql", required)
        self.assertIn("202612190003_affiliate_link_staging.sql", required)
        self.assertIn("202612190004_enable_jrc_finds_realtime.sql", required)
        self.assertIn(
            "board_name,slug,description,daily_target,is_active,created_at,updated_at",
            preflight.REQUIRED_COLUMNS["agent_board_settings"],
        )
        self.assertIn("affiliate_url", preflight.REQUIRED_COLUMNS["agent_product_candidates"])
        self.assertIn("affiliate_link_verified_at", preflight.REQUIRED_COLUMNS["agent_product_candidates"])

    def test_consolidated_setup_contains_every_required_agent_migration(self):
        setup = Path(__file__).resolve().parents[1] / "supabase" / "setup_all.sql"
        sql = setup.read_text(encoding="utf-8")
        for migration in preflight.REQUIRED_MIGRATIONS:
            self.assertIn(migration, sql)


    def test_consolidated_setup_preserves_migration_order_and_base_prerequisite(self):
        root = Path(__file__).resolve().parents[1]
        setup = (root / "supabase" / "setup_all.sql").read_text(encoding="utf-8")
        base = root / "supabase" / "migrations" / "202611010001_initial_schema.sql"
        self.assertTrue(base.is_file())
        positions = [setup.index(migration) for migration in preflight.REQUIRED_MIGRATIONS]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("202611010001_initial_schema.sql", setup.splitlines()[3])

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
