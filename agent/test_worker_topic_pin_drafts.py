import unittest
from unittest.mock import patch

import worker


class PinterestTopicPinDraftTests(unittest.TestCase):
    def test_approved_opportunity_creates_only_informational_pins(self):
        inserted = []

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
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "build_informational_pin_drafts", return_value=drafts):
                worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1"}})

        self.assertEqual(len(inserted), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in inserted))
        self.assertTrue(all(row["destination_url"] is None for row in inserted))
        self.assertTrue(all(row.get("product_candidate_id") is None for row in inserted))
        self.assertTrue(all(row["opportunity_id"] == "opportunity-1" for row in inserted))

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
