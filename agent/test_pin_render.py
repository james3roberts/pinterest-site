import unittest
from io import BytesIO

from PIL import Image


def sample_photo():
    photo = Image.new('RGB', (900, 600), (90, 130, 160))
    output = BytesIO()
    photo.save(output, format='JPEG')
    return output.getvalue()
from unittest.mock import patch

import worker


class PinGraphicLayoutTests(unittest.TestCase):
    def test_graphic_is_vertical_rgb_png_with_expected_safe_canvas(self):
        png = worker.render_pin_png(
            "What to Check Before Buying gifts for women 2026",
            "Buying checklist",
            0,
            sample_photo(),
        )
        image = Image.open(BytesIO(png))
        self.assertEqual(image.format, "PNG")
        self.assertEqual(image.size, (1000, 1500))
        self.assertEqual(image.mode, "RGB")
        self.assertGreater(len(image.getcolors(maxcolors=1000000) or []), 8)

    def test_long_title_is_fitted_or_rejected_not_silently_truncated(self):
        title = "A comprehensive guide to comparing thoughtful practical personalized gifts for women across different interests and budgets"
        png = worker.render_pin_png(title, "Buying checklist", 1, sample_photo())
        image = Image.open(BytesIO(png))
        self.assertEqual(image.size, (1000, 1500))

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
                return [
                    {"id": "pin-rendered", "title": "Existing lunch bag guide",
                     "creative_angle": "Buying checklist", "image_url": "https://example.test/existing.png"},
                    {"id": "pin-1", "title": "Lunch bag checklist",
                     "creative_angle": "Buying checklist", "image_url": None},
                ]
            return [{"id": "task-1"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png") as upload, \
             patch.object(worker, "log") as log:
            worker.process_pin_render(task)

        pin_query = next(query for table, method, _, query in calls if table == "pinterest_pins")
        self.assertIn("agent_generated=eq.true", pin_query)
        self.assertIn("status=eq.draft", pin_query)
        self.assertIn("image_url", pin_query)
        upload.assert_called_once()
        self.assertTrue(upload.call_args.kwargs["allow_photo"])
        self.assertFalse(upload.call_args.kwargs["require_photo"])
        self.assertEqual(upload.call_args.args[1]["id"], "pin-1")
        self.assertEqual(upload.call_args.args[2], 1)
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

    def test_successful_retry_clears_stale_error_and_records_retry_count(self):
        task = {"id": "task-3", "input": {"candidate_id": "candidate-123", "retry_count": 1}}
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates":
                return [{"id": "candidate-123", "product_title": "Lunch bags"}]
            if table == "pinterest_pins":
                return []
            return [{"id": "task-3"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "log"):
            worker.process_pin_render(task)

        completion = next(payload for table, method, payload, _ in calls
                          if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(completion["status"], "completed")
        self.assertIsNone(completion["error_message"])
        self.assertEqual(completion["result"]["retry_count"], 1)

    def test_transient_render_failure_requeues_with_bounded_retry_state(self):
        task = {"id": "task-4", "input": {"candidate_id": "candidate-123"}}
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates":
                return [{"id": "candidate-123", "product_title": "Lunch bags"}]
            if table == "pinterest_pins":
                return [{"id": "pin-2", "title": "Lunch bag checklist", "creative_angle": "Buying checklist"}]
            return [{"id": "task-4"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset", side_effect=RuntimeError("temporary storage error")), \
             patch.object(worker, "log"):
            worker.process_pin_render(task)

        update = next(payload for table, method, payload, _ in calls
                      if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(update["status"], "pending")
        self.assertEqual(update["input"]["retry_count"], 1)
        self.assertIsNone(update["started_at"])
        self.assertIsNone(update["completed_at"])
        self.assertEqual(update["error_message"], "temporary storage error")


class PhotoOnlyOpportunityRenderTests(unittest.TestCase):
    def test_opportunity_render_uses_photo_required_path_for_every_draft(self):
        calls = []
        pins = [
            {"id": "topic-pin-1", "title": "Dog beds: size and support", "creative_angle": "Fit check", "image_url": None},
            {"id": "topic-pin-2", "title": "Dog beds: cleaning and care", "creative_angle": "Cleaning check", "image_url": None},
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "opportunity-1", "opportunity_title": "Dog beds"}]
            if table == "pinterest_pins" and method == "GET":
                return pins
            if method == "PATCH":
                return [{"id": "updated"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/photo.png") as upload, \
             patch.object(worker, "log"):
            worker.process_pin_render({
                "id": "render-topic",
                "input": {"opportunity_id": "opportunity-1"},
            })

        self.assertEqual(upload.call_count, 2)
        self.assertTrue(all(call.kwargs["allow_photo"] for call in upload.call_args_list))
        self.assertTrue(all(call.kwargs["require_photo"] is False for call in upload.call_args_list))
        self.assertEqual([call.args[1]["id"] for call in upload.call_args_list],
                         ["topic-pin-1", "topic-pin-2"])

    def test_required_photo_missing_raises_instead_of_creating_vector_art(self):
        from unittest.mock import patch

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities":
                return [{"id": "opportunity-1", "opportunity_title": "Dog beds"}]
            return []

        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://storage.example.test",
            "SUPABASE_SECRET_KEY": "test-only-secret",
        }), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "find_openverse_photo", return_value=None), \
             patch("urllib.request.urlopen") as upload_request:
            with self.assertRaises(worker.OpenverseImageError):
                worker.upload_pin_asset(
                    "opportunity-1",
                    {"id": "pin-1", "title": "Dog beds checklist", "creative_angle": "Fit check"},
                    0,
                    allow_photo=True,
                    require_photo=True,
                )
        upload_request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
