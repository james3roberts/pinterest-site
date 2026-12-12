import unittest
from unittest.mock import patch

import worker


class PremiumGraphicRefreshTests(unittest.TestCase):
    def test_only_old_agent_generated_informational_drafts_are_queued(self):
        pins = [
            {"id": "pin-old", "product_candidate_id": "candidate-old",
             "image_url": "https://storage.test/old.png"},
            {"id": "pin-current", "product_candidate_id": "candidate-current",
             "image_url": "https://storage.test/current.png"},
        ]
        queued = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return pins
            if table == "media_assets" and method == "GET":
                if "old.png" in query:
                    return [{"id": "asset-old", "alt_text": "JRC Gear Guide Pin graphic: old"}]
                return [{"id": "asset-current", "alt_text": "JRC Gear Guide Pin graphic v2: current"}]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                queued.append(payload)
                return [{"id": "task-new"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_premium_pin_graphics()

        self.assertEqual(result["pins_checked"], 2)
        self.assertEqual(result["candidates_queued"], 1)
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["input"]["candidate_id"], "candidate-old")
        self.assertTrue(queued[0]["input"]["regenerate_existing"])

    def test_does_not_queue_when_all_graphics_are_current(self):
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-1", "product_candidate_id": "candidate-1",
                         "image_url": "https://storage.test/current.png"}]
            if table == "media_assets" and method == "GET":
                return [{"id": "asset-1", "alt_text": "JRC Gear Guide Pin graphic v2: current"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            result = worker.ensure_premium_pin_graphics()

        self.assertEqual(result["candidates_queued"], 0)


if __name__ == "__main__":
    unittest.main()
