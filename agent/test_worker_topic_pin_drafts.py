import unittest
from unittest.mock import patch

import worker


class PinterestTopicPinDraftTests(unittest.TestCase):
    def test_approved_opportunity_uses_buyer_oriented_commercial_copy_with_non_affiliate_search_links(self):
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
            {"title": "What to Check Before Buying Dog Beds", "description": "Compare pet size, support, and cleaning.",
             "creative_angle": "Buying checklist", "pin_type": "commercial", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Pet Essentials"},
            {"title": "Dog Beds: 5 Details Worth Comparing", "description": "Compare dimensions, support, covers, and materials.",
             "creative_angle": "Feature comparison", "pin_type": "commercial", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Pet Essentials"},
        ]
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "build_pin_drafts", return_value=drafts) as build, \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png") as upload:
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1", "daily_target": 2}})

        self.assertEqual(len(inserted), 2)
        self.assertTrue(all(row["pin_type"] == "commercial" for row in inserted))
        self.assertIn("Before Buying", inserted[0]["title"])
        self.assertEqual(build.call_args.args[0], "Dog Beds")
        self.assertEqual(build.call_args.kwargs["max_drafts"], 5)
        self.assertTrue(all(row["destination_url"] == "https://www.amazon.com/s?k=Dog+Beds" for row in inserted))
        self.assertTrue(all(row.get("product_candidate_id") is None for row in inserted))
        self.assertTrue(all(row["opportunity_id"] == "opportunity-1" for row in inserted))
        self.assertEqual(upload.call_count, 2)
        self.assertEqual(len(image_updates), 2)
        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["pin_drafts_present"], 2)
        self.assertIn("Non-affiliate Amazon search destination", task_updates[-1]["result"]["destination_policy"])


    def test_queued_topic_task_rechecks_account_budget_before_creating_drafts(self):
        inserted = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "opportunity-1", "opportunity_title": "Dog Beds",
                         "niche": "pets", "status": "approved", "score": 82, "evidence": []}]
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{"id": f"pin-{index}"} for index, _ in enumerate(payload)]
            return [{"id": "ok"}]

        drafts = [
            {"title": f"Dog Beds comparison {index}", "description": "Compare useful features.",
             "creative_angle": "Feature comparison", "pin_type": "commercial",
             "status": "draft", "keywords": ["dog beds"], "agent_generated": True}
            for index in range(3)
        ]
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "remaining_daily_commercial_pin_budget", return_value=1), \
             patch.object(worker, "build_pin_drafts", return_value=drafts), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png"):
            worker.process_topic_pin_drafts({
                "id": "task-1",
                "input": {"opportunity_id": "opportunity-1", "daily_target": 5},
            })

        self.assertEqual(len(inserted), 1)
        self.assertEqual(inserted[0]["pin_type"], "commercial")

    def test_legacy_topic_repair_only_matches_unpublished_save_first_search_drafts(self):
        legacy = {
            "status": "draft",
            "pin_type": "commercial",
            "agent_generated": True,
            "creative_angle": "Quick reference — Dog Beds",
            "destination_url": "https://www.amazon.com/s?k=Dog+Beds",
        }
        self.assertTrue(worker.is_legacy_mislabeled_topic_draft(legacy))

        protected = [
            {**legacy, "status": "ready"},
            {**legacy, "agent_generated": False},
            {**legacy, "destination_url": "https://www.amazon.com/dp/B000000000"},
            {**legacy, "creative_angle": "Buying checklist"},
            {**legacy, "destination_url": None},
        ]
        for pin in protected:
            with self.subTest(pin=pin):
                self.assertFalse(worker.is_legacy_mislabeled_topic_draft(pin))


    def test_upload_pin_asset_uses_original_art_when_openverse_is_unavailable(self):
        from unittest.mock import MagicMock
        import os

        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b""
        media_writes = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{"opportunity_title": "Dog beds"}]
            if table == "media_assets" and method == "GET":
                return []
            if table == "media_assets" and method == "POST":
                media_writes.append(payload)
                return [{"id": "media-1"}]
            return []

        with (
            patch.dict("os.environ", {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_test",
            }, clear=False),
            patch.object(worker, "db", side_effect=fake_db),
            patch.object(worker, "find_openverse_photo", side_effect=RuntimeError("HTTP 429")),
            patch.object(worker, "render_pin_png", return_value=b"png") as render,
            patch.object(worker.urllib.request, "urlopen", return_value=response),
        ):
            result = worker.upload_pin_asset(
                "opportunity-1",
                {"id": "pin-1", "title": "Dog beds checklist"},
                variant=2,
            )

        self.assertTrue(result.endswith("/opportunity-1/pin-1.png"))
        self.assertEqual(render.call_args.args[-1], b"")
        self.assertIn("JRC Gear Guide Pin graphic v2:", media_writes[0]["alt_text"])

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
