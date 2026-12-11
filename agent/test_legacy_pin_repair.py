import unittest
from unittest.mock import patch

import worker


class LegacyCommercialDraftRepairTests(unittest.TestCase):
    def test_unverified_candidate_repairs_only_draft_commercial_pins(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates" and method == "GET":
                return [{
                    "id": "candidate-1",
                    "status": "pin_drafts_created",
                    "asin": None,
                    "amazon_url": None,
                    "listing_verified_at": None,
                }]
            if table == "pinterest_pins" and method == "GET":
                self.assertIn("status=eq.draft", query)
                self.assertIn("pin_type=eq.commercial", query)
                return [{"id": "pin-draft"}]
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIn("status=eq.draft", query)
                self.assertIn("pin_type=eq.commercial", query)
                return [{"id": "pin-draft"}]
            if table == "agent_product_candidates" and method == "PATCH":
                self.assertEqual(payload["status"], "needs_listing_review")
                return [{"id": "candidate-1"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_unverified_commercial_drafts()

        self.assertEqual(result["legacy_pins_repaired"], 1)
        self.assertEqual(result["candidate_statuses_reset"], 1)
        self.assertEqual(result["candidates_checked"], 1)

    def test_verified_candidate_is_left_untouched(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates" and method == "GET":
                return [{
                    "id": "candidate-verified",
                    "status": "pin_drafts_created",
                    "asin": "B012345678",
                    "amazon_url": "https://www.amazon.com/dp/B012345678",
                    "listing_verified_at": "2026-12-11T12:00:00Z",
                }]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_unverified_commercial_drafts()

        self.assertEqual(result["verified_candidates_skipped"], 1)
        self.assertEqual(result["legacy_pins_repaired"], 0)
        self.assertFalse(any(method == "PATCH" for _, method, _, _ in calls))


if __name__ == "__main__":
    unittest.main()
