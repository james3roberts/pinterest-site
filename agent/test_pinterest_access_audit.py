import os
import unittest
from unittest.mock import patch

import audit_pinterest_access as audit


class PinterestAccessAuditTests(unittest.TestCase):
    def test_reports_live_read_checks_without_exposing_credentials(self):
        fake = {"items": [{"id": "one"}]}
        with (
            patch.dict(os.environ, {
                "PINTEREST_ENVIRONMENT": "production",
                "PINTEREST_ACCESS_TIER": "trial",
                "PINTEREST_CLIENT_ID": "app-id",
                "PINTEREST_CLIENT_SECRET": "never-print-this",
                "PINTEREST_ACCESS_TOKEN": "never-print-this-token",
                "PINTEREST_TRENDS_ACCESS_TOKEN": "trends-token",
                "PINTEREST_TRENDS_GRANTED_SCOPES": "user_accounts:read",
                "PINTEREST_REFRESH_TOKEN": "refresh",
                "PINTEREST_GRANTED_SCOPES": "user_accounts:read boards:read pins:read pins:write boards:write",
            }, clear=False),
            patch.object(audit, "_api_json", return_value=fake) as api,
            patch.object(audit, "fetch_trending_keywords", return_value={"trends": [{"keyword": "gift ideas"}]}),
            patch.object(audit, "fetch_trending_product_categories", return_value=[{"product_category": "DOG_BEDS"}]),
        ):
            report = audit.collect_report()

        self.assertEqual(len(report["publisher_checks"]), 3)
        self.assertTrue(all(row["ok"] for row in report["publisher_checks"].values()))
        self.assertTrue(report["publisher_write_scopes_recorded"]["pins:write"])
        self.assertEqual(report["trends_checks"]["growing_keywords"]["items_returned"], 1)
        self.assertEqual(api.call_count, 3)

    def test_can_obtain_trends_token_in_memory_without_persisting_it(self):
        with (
            patch.dict(os.environ, {
                "PINTEREST_TRENDS_ACCESS_TOKEN": "",
                "PINTEREST_CLIENT_ID": "app-id",
                "PINTEREST_CLIENT_SECRET": "secret",
                "PINTEREST_ACCESS_TOKEN": "",
                "PINTEREST_REFRESH_TOKEN": "",
            }, clear=False),
            patch.object(audit, "request_trends_token", return_value={
                "access_token": "temporary-token", "scope": "user_accounts:read"
            }),
            patch.object(audit, "_api_json", return_value={"items": []}),
            patch.object(audit, "fetch_trending_keywords", return_value={"trends": []}),
            patch.object(audit, "fetch_trending_product_categories", return_value=[]),
        ):
            report = audit.collect_report()
            self.assertEqual(os.environ.get("PINTEREST_TRENDS_ACCESS_TOKEN"), "")

        self.assertTrue(report["trends_token_obtained_in_memory"])
        self.assertNotIn("PINTEREST_TRENDS_ACCESS_TOKEN", os.environ)
        self.assertIn("user_accounts:read", report["trends_scope_recorded"])

    def test_trends_can_fall_back_to_the_user_authorized_publisher_token(self):
        with (
            patch.dict(os.environ, {
                "PINTEREST_TRENDS_ACCESS_TOKEN": "",
                "PINTEREST_CLIENT_ID": "",
                "PINTEREST_CLIENT_SECRET": "",
                "PINTEREST_ACCESS_TOKEN": "publisher-token",
                "PINTEREST_GRANTED_SCOPES": "user_accounts:read boards:read pins:read",
            }, clear=False),
            patch.object(audit, "_api_json", return_value={"items": []}),
            patch.object(audit, "fetch_trending_keywords", return_value={"trends": []}),
            patch.object(audit, "fetch_trending_product_categories", return_value=[]),
        ):
            report = audit.collect_report()

        self.assertEqual(report["trends_token_source"], "publisher OAuth token fallback")
        self.assertTrue(report["trends_checks"]["growing_keywords"]["ok"])

    def test_missing_publisher_token_is_reported_without_refresh_attempt(self):
        with patch.dict(os.environ, {
            "PINTEREST_ACCESS_TOKEN": "",
            "PINTEREST_REFRESH_TOKEN": "",
            "PINTEREST_TRENDS_ACCESS_TOKEN": "",
            "PINTEREST_CLIENT_ID": "",
            "PINTEREST_CLIENT_SECRET": "",
        }, clear=False):
            report = audit.collect_report()

        self.assertEqual(report["publisher_checks"], {})
        self.assertTrue(any("No publisher access token" in item for item in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
