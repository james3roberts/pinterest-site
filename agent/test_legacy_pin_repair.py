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
                    "id": "candidate-1", "status": "pin_drafts_created",
                    "asin": None, "amazon_url": None, "listing_verified_at": None,
                }]
            if table == "pinterest_pins" and method == "GET":
                if "product_candidate_id" in query:
                    return [{"id": "pin-draft"}]
                return []
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIsNone(payload["image_url"])
                self.assertIn("status=eq.draft", query)
                self.assertIn("pin_type=eq.commercial", query)
                return [{"id": "pin-draft"}]
            if table == "agent_product_candidates" and method == "PATCH":
                self.assertEqual(payload["status"], "needs_listing_review")
                return [{"id": "candidate-1"}]
            return []

        with patch.dict("os.environ", {
            "JRC_AMAZON_ASSOCIATES_APPROVED": "false",
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "false",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_commercial_drafts_until_affiliate_ready()

        self.assertEqual(result["legacy_pins_repaired"], 1)
        self.assertEqual(result["candidate_statuses_reset"], 1)
        self.assertEqual(result["candidates_checked"], 1)

    def test_verified_candidate_drafts_are_also_downgraded_before_affiliate_approval(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_product_candidates" and method == "GET":
                return [{
                    "id": "candidate-verified", "status": "verified",
                    "asin": "B012345678",
                    "amazon_url": "https://www.amazon.com/dp/B012345678",
                    "listing_verified_at": "2026-12-11T12:00:00Z",
                    "affiliate_status": "eligible",
                    "affiliate_url": "https://www.amazon.com/dp/B012345678?tag=jrcfinds-20",
                    "affiliate_link_verified_at": "2026-12-11T12:30:00Z",
                }]
            if table == "pinterest_pins" and method == "GET":
                if "product_candidate_id" in query:
                    return [{"id": "pin-verified"}]
                return []
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIsNone(payload["image_url"])
                return [{"id": "pin-verified"}]
            return []

        with patch.dict("os.environ", {
            "JRC_AMAZON_ASSOCIATES_APPROVED": "false",
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "false",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_commercial_drafts_until_affiliate_ready()

        self.assertEqual(result["verified_candidates_skipped"], 0)
        self.assertEqual(result["legacy_pins_repaired"], 1)
        self.assertEqual(result["candidate_statuses_reset"], 0)



    def test_approved_candidate_keeps_only_the_exact_verified_affiliate_destination(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_product_candidates" and method == "GET":
                return [{
                    "id": "candidate-verified", "status": "verified",
                    "asin": "B012345678",
                    "amazon_url": "https://www.amazon.com/dp/B012345678",
                    "listing_verified_at": "2026-12-11T12:00:00Z",
                    "affiliate_status": "eligible",
                    "affiliate_url": "https://www.amazon.com/dp/B012345678?tag=jrcfinds-20",
                    "affiliate_link_verified_at": "2026-12-11T12:30:00Z",
                }]
            if table == "pinterest_pins" and method == "GET":
                if "product_candidate_id" in query:
                    return [{"id": "pin-wrong-destination", "product_candidate_id": "candidate-verified",
                             "destination_url": "https://www.amazon.com/dp/B012345678"}]
                return []
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIsNone(payload["image_url"])
                return [{"id": "pin-wrong-destination"}]
            return []

        with patch.dict("os.environ", {
            "JRC_AMAZON_ASSOCIATES_APPROVED": "true",
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "true",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_commercial_drafts_until_affiliate_ready()

        self.assertEqual(result["verified_candidates_skipped"], 1)
        self.assertEqual(result["legacy_pins_repaired"], 1)

    def test_orphaned_commercial_drafts_are_downgraded_without_product_evidence(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_product_candidates" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "orphan-pin", "product_candidate_id": None}]
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIsNone(payload["image_url"])
                return [{"id": "orphan-pin"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_commercial_drafts_until_affiliate_ready()

        self.assertEqual(result["legacy_topic_drafts_repaired"], 1)

    def test_verified_candidate_is_preserved_only_when_affiliate_stage_is_enabled(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates" and method == "GET":
                return [{
                    "id": "candidate-verified", "status": "verified",
                    "asin": "B012345678",
                    "amazon_url": "https://www.amazon.com/dp/B012345678",
                    "listing_verified_at": "2026-12-11T12:00:00Z",
                    "affiliate_status": "eligible",
                    "affiliate_url": "https://www.amazon.com/dp/B012345678?tag=jrcfinds-20",
                    "affiliate_link_verified_at": "2026-12-11T12:30:00Z",
                }]
            return []

        with patch.dict("os.environ", {
            "JRC_AMAZON_ASSOCIATES_APPROVED": "true",
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "true",
        }, clear=False), patch.object(worker, "db", side_effect=fake_db):
            result = worker.repair_legacy_commercial_drafts_until_affiliate_ready()

        self.assertEqual(result["verified_candidates_skipped"], 1)
        self.assertEqual(result["legacy_pins_repaired"], 0)
        self.assertFalse(any(method == "PATCH" for _, method, _, _ in calls))


if __name__ == "__main__":
    unittest.main()
