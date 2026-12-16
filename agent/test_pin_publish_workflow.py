import os
import tempfile
from pathlib import Path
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
            "pin_type": "commercial",
            "board_name": "Work Gear & Tools",
            "status": "queued",
            "article_id": None,
            "pinterest_pin_id": None,
            "pinterest_url": None,
        }


    def test_expiring_oauth_token_is_refreshed_and_persisted_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            env_path = Path(directory) / ".env"
            env_path.write_text("SUPABASE_URL=https://example.supabase.co\n", encoding="utf-8")
            refreshed = {
                "access_token": "new-access",
                "refresh_token": "new-refresh",
                "access_token_expires_at": 9999999999,
                "refresh_token_expires_at": 99999999999,
            }
            with (
                patch.object(worker, "ENV_FILE", env_path),
                patch.dict(os.environ, {
                    "PINTEREST_ACCESS_TOKEN": "",
                    "PINTEREST_CLIENT_ID": "client-id",
                    "PINTEREST_CLIENT_SECRET": "client-secret",
                    "PINTEREST_REFRESH_TOKEN": "old-refresh",
                    "PINTEREST_ACCESS_TOKEN_EXPIRES_AT": "",
                }, clear=False),
                patch.object(worker, "refresh_access_token", return_value=refreshed) as refresh,
            ):
                token = worker.get_pinterest_access_token()
            self.assertEqual(token, "new-access")
            refresh.assert_called_once()
            stored = env_path.read_text(encoding="utf-8")
            self.assertIn("PINTEREST_ACCESS_TOKEN=new-access", stored)
            self.assertIn("PINTEREST_REFRESH_TOKEN=new-refresh", stored)
            self.assertEqual(env_path.stat().st_mode & 0o777, 0o600)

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
        self.assertEqual(published["publish_environment"], "production")
        self.assertEqual(published["publish_access_tier"], "trial")

    def test_approved_informational_pin_publishes_without_a_destination_link(self):
        pin = self.approved_pin()
        pin.update({"pin_type": "informational", "destination_url": None})
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET": return [pin]
            return [{"id": "row-1"}]
        with (
            patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}, clear=False),
            patch.object(worker, "db", side_effect=fake_db),
            patch.object(worker, "find_or_create_board", return_value={"id": "board-info", "name": "Everyday Buying Guides"}),
            patch.object(worker, "create_image_pin", return_value={"id": "info-123"}) as create_pin,
            patch.object(worker, "log"),
        ):
            worker.process_pin_publish({"id": "task-info", "input": {"pin_id": "pin-row-1"}})
        create_pin.assert_called_once()
        self.assertEqual(create_pin.call_args.kwargs["link"], "")
        updates = [call[2] for call in calls if call[0] == "pinterest_pins" and call[1] == "PATCH"]
        self.assertIn("published", [item.get("status") for item in updates])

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


    def test_published_guide_destination_must_use_exact_guide_path(self):
        pin = self.approved_pin()
        pin["article_id"] = "article-1"
        pin["destination_url"] = "https://jrc.example/not-guides/work-gloves"

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return [pin]
            if table == "articles":
                return [{"status": "published", "slug": "work-gloves"}]
            return [{"id": "row"}]

        with (
            patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}, clear=False),
            patch.object(worker, "db", side_effect=fake_db),
            patch.object(worker, "find_or_create_board") as board_lookup,
            patch.object(worker, "create_image_pin") as create_pin,
            patch.object(worker, "log"),
        ):
            worker.process_pin_publish({"id": "task-5", "input": {"pin_id": "pin-row-1"}})
        board_lookup.assert_not_called()
        create_pin.assert_not_called()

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
