import unittest
from unittest.mock import patch

import worker


class PinRenderSelectionTests(unittest.TestCase):
    def test_render_only_selects_unrendered_agent_generated_drafts(self):
        candidate_id = "candidate-123"
        task = {"id": "task-1", "input": {"candidate_id": candidate_id}}
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates":
                return [{"id": candidate_id, "product_title": "Insulated lunch bags"}]
            if table == "pinterest_pins":
                return [{"id": "pin-1", "title": "Lunch bag checklist", "creative_angle": "Buying checklist"}]
            return [{"id": "task-1"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png") as upload, \
             patch.object(worker, "log") as log:
            worker.process_pin_render(task)

        pin_query = next(query for table, method, _, query in calls if table == "pinterest_pins")
        self.assertIn("agent_generated=eq.true", pin_query)
        self.assertIn("status=eq.draft", pin_query)
        self.assertIn("image_url=is.null", pin_query)
        upload.assert_called_once()
        self.assertEqual(upload.call_args.args[1]["id"], "pin-1")
        self.assertTrue(any(table == "pinterest_pins" and method == "PATCH" for table, method, _, _ in calls))
        log.assert_called_once()

    def test_missing_candidate_does_not_attempt_to_render(self):
        task = {"id": "task-2", "input": {"candidate_id": "missing"}}
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates":
                return []
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset") as upload, \
             patch.object(worker, "log"):
            worker.process_pin_render(task)

        upload.assert_not_called()
        self.assertFalse(any(table == "pinterest_pins" for table, _, _, _ in calls))


if __name__ == "__main__":
    unittest.main()
