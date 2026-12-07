import os
import unittest
from unittest.mock import patch

import worker
from pinterest_publisher import PinterestPublishError


class PinPublishWorkflowTests(unittest.TestCase):
    def approved_pin(self):
        return {
            "id": "pin-row-1",
            "title": "Work gloves buying checklist",
            "description": "Compare fit and materials.",
            "image_url": "https://cdn.example/pin.png",
            "destination_url": "https://jrc.example/guides/work-gloves",
            "board_name": "Work Gear & Tools",
            "status": "queued",
            "article_id": None,
            "pinterest_pin_id": None,
            "pinterest_url": None,
        }

    def test_approved_pin_uses_matched_board_and_records_remote_publication(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [self.approved_pin()]
            return [{"id": "row-1"}]

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}, clear=False),              patch.object(worker, "db", side_effect=fake_db),              patch.object(worker, "find_or_create_board", return_value={"id": "board-99", "name": "Work Gear & Tools"}) as board_lookup,              patch.object(worker, "create_image_pin", return_value={"id": "pinterest-123"}) as create_pin,              patch.object(worker, "log"):
            worker.process_pin_publish({"id": "task-1", "input": {"pin_id": "pin-row-1"}})

        board_lookup.assert_called_once()
        self.assertEqual(board_lookup.call_args.kwargs["board_name"], "Work Gear & Tools")
        create_pin.assert_called_once()
        self.assertEqual(create_pin.call_args.kwargs["board_id"], "board-99")
        updates = [call[2] for call in calls if call[0] == "pinterest_pins" and call[1] == "PATCH"]
        self.assertIn("publishing", [item.get("status") for item in updates])
        published = next(item for item in updates if item.get("status") == "published")
        self.assertEqual(published["pinterest_pin_id"], "pinterest-123")
        self.assertEqual(published["pinterest_url"], "https://www.pinterest.com/pin/pinterest-123/")

    def test_ambiguous_pinterest_write_is_not_retried_and_pin_becomes_unknown(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [self.approved_pin()]
            return [{"id": "row-1"}]

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}, clear=False),              patch.object(worker, "db", side_effect=fake_db),              patch.object(worker, "find_or_create_board", return_value={"id": "board-99", "name": "Work Gear & Tools"}),              patch.object(worker, "create_image_pin", side_effect=PinterestPublishError("timed out", outcome_unknown=True)) as create_pin,              patch.object(worker, "log"):
            worker.process_pin_publish({"id": "task-2", "input": {"pin_id": "pin-row-1"}})

        create_pin.assert_called_once()
        updates = [call[2] for call in calls if call[0] == "pinterest_pins" and call[1] == "PATCH"]
        self.assertIn("publish_unknown", [item.get("status") for item in updates])

    def test_already_published_pin_is_not_created_again(self):
        pin = self.approved_pin()
        pin.update({"status": "published", "pinterest_pin_id": "already-there"})
        db_calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            db_calls.append((table, method, payload, query))
            return [pin] if table == "pinterest_pins" and method == "GET" else [{"id": "task"}]

        with patch.object(worker, "db", side_effect=fake_db),              patch.object(worker, "find_or_create_board") as board_lookup,              patch.object(worker, "create_image_pin") as create_pin:
            worker.process_pin_publish({"id": "task-3", "input": {"pin_id": "pin-row-1"}})
        board_lookup.assert_not_called()
        create_pin.assert_not_called()
        self.assertTrue(any(call[2] and call[2].get("status") == "completed" for call in db_calls if call[0] == "agent_tasks"))

    def test_article_link_must_be_published_and_match_public_site(self):
        pin = self.approved_pin()
        pin["article_id"] = "article-1"

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [pin]
            if table == "articles":
                return [{"status": "draft", "slug": "work-gloves"}]
            return [{"id": "row"}]

        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token", "PUBLIC_SITE_URL": "https://jrc.example"}, clear=False),              patch.object(worker, "db", side_effect=fake_db),              patch.object(worker, "find_or_create_board") as board_lookup,              patch.object(worker, "create_image_pin") as create_pin,              patch.object(worker, "log"):
            worker.process_pin_publish({"id": "task-4", "input": {"pin_id": "pin-row-1"}})
        board_lookup.assert_not_called()
        create_pin.assert_not_called()


if __name__ == "__main__":
    unittest.main()
