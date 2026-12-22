import unittest
from unittest.mock import patch

import worker


class LegacyPinCopyRefreshTests(unittest.TestCase):
    def test_legacy_drafts_are_rewritten_without_photos_or_destinations(self):
        calls = []
        legacy_rows = [
            {"id": "old-1", "title": "What to Check Before Buying dog beds", "opportunity_id": "op-1"},
            {"id": "old-2", "title": "What to Check Before Buying orthopedic dog beds", "opportunity_id": "op-1"},
        ]
        opportunity = {
            "id": "op-1",
            "opportunity_title": "dog beds",
            "niche": "Pets",
            "evidence": [{
                "headline": "orthopedic dog beds",
                "metadata": {"record_type": "pinterest_category_related_search"},
            }],
        }
        generated = [
            {"title": "Dog Beds: 3 Things to Compare", "description": "Compare comfort, care, and fit.",
             "creative_angle": "Quick reference — dog beds", "keywords": ["dog beds"]},
            {"title": "A Dog Beds Checklist", "description": "Check size, care, and support.",
             "creative_angle": "Planning checklist — dog beds", "keywords": ["dog beds", "checklist"]},
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return legacy_rows
            if table == "agent_opportunities" and method == "GET":
                return [opportunity]
            if table == "agent_decision_feedback" and method == "GET":
                return [{"reason_category": "Text is hard to read or poorly arranged"}]
            if table == "pinterest_pins" and method == "PATCH":
                self.assertEqual(payload["pin_type"], "informational")
                self.assertIsNone(payload["destination_url"])
                self.assertIsNone(payload["image_url"])
                self.assertEqual(payload["board_name"], "Dog Beds & Pet Comfort")
                self.assertIn("manual_upload_copied_at=is.null", query)
                return [{"id": "updated"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "build_daily_topic_pin_drafts", return_value=generated) as builder:
            result = worker.refresh_legacy_informational_topic_drafts()

        self.assertEqual(result["legacy_drafts_found"], 2)
        self.assertEqual(result["legacy_drafts_refreshed"], 2)
        self.assertEqual(result["legacy_drafts_skipped"], 0)
        self.assertEqual(builder.call_args.kwargs["related_searches"], ["orthopedic dog beds"])
        self.assertEqual(builder.call_args.kwargs["feedback"][0]["reason_category"],
                         "Text is hard to read or poorly arranged")

    def test_no_legacy_titles_means_no_updates(self):
        with patch.object(worker, "db", return_value=[
            {"id": "new-1", "title": "A Dog Beds Checklist", "opportunity_id": "op-1"},
        ]):
            result = worker.refresh_legacy_informational_topic_drafts()
        self.assertEqual(result["legacy_drafts_refreshed"], 0)


if __name__ == "__main__":
    unittest.main()
