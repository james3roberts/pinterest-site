import unittest
from unittest.mock import patch

import worker


class PinterestTopicPinDraftTests(unittest.TestCase):
    def test_approved_opportunity_creates_only_informational_pins(self):
        inserted = []
        image_updates = []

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
        self.assertTrue(all(row["pin_type"] == "informational" for row in inserted))
        self.assertTrue(all(row["destination_url"] is None for row in inserted))
        self.assertTrue(all(row.get("product_candidate_id") is None for row in inserted))
        self.assertTrue(all(row["opportunity_id"] == "opportunity-1" for row in inserted))
        self.assertEqual(upload.call_count, 2)
        self.assertEqual(len(image_updates), 2)


    def test_existing_image_less_draft_blocks_new_batch_when_image_source_fails(self):
        writes = []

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
                return [{
                    "id": "old-pin",
                    "title": "Dog Beds: Quick Checklist",
                    "creative_angle": "Quick reference",
                    "image_url": None,
                    "status": "draft",
                }]
            writes.append((table, method, payload))
            return [{"id": "ok"}]

        with patch.object(worker, "db", side_effect=fake_db), \\
             patch.object(worker, "build_daily_topic_pin_drafts") as build, \\
             patch.object(worker, "upload_pin_asset", side_effect=RuntimeError("Wikimedia HTTP 429")):
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1"}})

        build.assert_not_called()
        self.assertFalse(any(table == "pinterest_pins" and method == "POST"
                             for table, method, _ in writes))

    def test_existing_image_less_draft_is_rendered_before_new_batch(self):
        events = []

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
                return [{
                    "id": "old-pin",
                    "title": "Dog Beds: Quick Checklist",
                    "creative_angle": "Quick reference",
                    "image_url": None,
                    "status": "draft",
                }]
            if table == "pinterest_pins" and method == "PATCH":
                events.append("old-image-saved")
                return [{"id": "old-pin"}]
            if table == "pinterest_pins" and method == "POST":
                events.append("new-batch-created")
                return [{"id": "new-pin"}]
            return [{"id": "ok"}]

        drafts = [{
            "title": "Dog Beds: Questions to Ask", "description": "Compare comfort.",
            "creative_angle": "Planning checklist", "pin_type": "informational",
            "status": "draft", "destination_url": None, "keywords": ["dog beds"],
            "agent_generated": True, "board_name": "Pet Essentials",
        }]

        def build_drafts(*args, **kwargs):
            events.append("new-drafts-built")
            return drafts

        with patch.object(worker, "db", side_effect=fake_db), \\
             patch.object(worker, "build_daily_topic_pin_drafts", side_effect=build_drafts), \\
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/old.png") as upload:
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1"}})

        self.assertEqual(upload.call_count, 2)
        self.assertLess(events.index("old-image-saved"), events.index("new-drafts-built"))
        self.assertLess(events.index("new-drafts-built"), events.index("new-batch-created"))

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
