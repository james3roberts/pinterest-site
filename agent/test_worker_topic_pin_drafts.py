import unittest
from unittest.mock import patch

import worker


class PinterestTopicPinDraftTests(unittest.TestCase):
    def test_approved_opportunity_creates_photo_backed_commercial_pins_with_non_affiliate_search_links(self):
        inserted = []
        image_updates = []
        task_updates = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1",
                    "opportunity_title": "Dog Beds",
                    "niche": "pets",
                    "status": "approved",
                    "score": 82,
                    "evidence": [],
                }]
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{"id": f"pin-{index}"} for index, _ in enumerate(payload)]
            if table == "pinterest_pins" and method == "PATCH" and payload and "image_url" in payload:
                image_updates.append(payload)
            if table == "agent_tasks" and method == "PATCH":
                task_updates.append(payload)
            return [{"id": "ok"}]

        drafts = [
            {"title": "Dog Beds: Quick Checklist", "description": "Compare fit and materials.",
             "creative_angle": "Quick reference", "pin_type": "informational", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Pet Essentials"},
            {"title": "Dog Beds: Questions to Ask", "description": "Think about comfort and cleaning.",
             "creative_angle": "Planning checklist", "pin_type": "informational", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Pet Essentials"},
        ]
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "build_daily_topic_pin_drafts", return_value=drafts), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png") as upload:
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1"}})

        self.assertEqual(len(inserted), 2)
        self.assertTrue(all(row["pin_type"] == "commercial" for row in inserted))
        self.assertTrue(all(row["destination_url"] == "https://www.amazon.com/s?k=Dog+Beds" for row in inserted))
        self.assertTrue(all(row.get("product_candidate_id") is None for row in inserted))
        self.assertTrue(all(row["opportunity_id"] == "opportunity-1" for row in inserted))
        self.assertEqual(upload.call_count, 2)
        self.assertEqual(len(image_updates), 2)
        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["pin_drafts_present"], 2)
        self.assertIn("Non-affiliate Amazon search destination", task_updates[-1]["result"]["destination_policy"])


    def test_upload_pin_asset_passes_requested_photo_variant_to_openverse(self):
        from unittest.mock import MagicMock
        import os

        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b""
        with (
            patch.dict("os.environ", {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_test",
            }, clear=False),
            patch.object(worker, "db", side_effect=[
                [{"product_title": "dog beds"}],
                [],
                [{"id": "media-1"}],
            ]),
            patch.object(worker, "find_openverse_photo", return_value={
                "content": b"photo", "title": "Dog on pet bed", "creator": "Creator",
                "license": "CC0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "source_url": "https://example.test/photo",
            }) as photo_search,
            patch.object(worker, "render_pin_png", return_value=b"png"),
            patch.object(worker.urllib.request, "urlopen", return_value=response),
        ):
            result = worker.upload_pin_asset(
                "candidate-1",
                {"id": "pin-1", "title": "Dog beds checklist"},
                variant=3,
            )

        self.assertTrue(result.endswith("/candidate-1/pin-1.png"))
        photo_search.assert_called_once_with("dog beds", variant=3)

    def test_unapproved_opportunity_does_not_create_pins(self):
        writes = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1",
                    "opportunity_title": "Dog Beds",
                    "niche": "pets",
                    "status": "discovered",
                    "score": 82,
                    "evidence": [],
                }]
            writes.append((table, method, payload))
            return [{"id": "ok"}]

        with patch.object(worker, "db", side_effect=fake_db):
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1"}})

        self.assertFalse(any(table == "pinterest_pins" and method == "POST" for table, method, _ in writes))


if __name__ == "__main__":
    unittest.main()
