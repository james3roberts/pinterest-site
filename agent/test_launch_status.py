import unittest
from unittest.mock import Mock

from launch_status import collect_status


class LaunchStatusTests(unittest.TestCase):
    def test_counts_review_ready_and_incomplete_drafts(self):
        calls = []
        def db(table, method="GET", payload=None, query=""):
            calls.append((table, query))
            if table == "agent_tasks":
                return [{"task_type": "topic_pin_drafts", "status": "completed"}]
            return [
                {"id": "1", "status": "draft", "pin_type": "informational",
                 "title": "Info", "description": "Save this", "image_url": "https://cdn.test/1.png"},
                {"id": "2", "status": "draft", "pin_type": "commercial",
                 "title": "Shopping", "description": "Compare", "image_url": "https://cdn.test/2.png",
                 "destination_url": "https://retailer.test/search"},
                {"id": "3", "status": "draft", "pin_type": "commercial",
                 "title": "Missing link", "description": "Compare", "image_url": "https://cdn.test/3.png"},
                {"id": "4", "status": "draft", "pin_type": "informational",
                 "title": "Missing photo", "description": "Save this"},
                {"id": "5", "status": "published", "pin_type": "commercial"},
                {"id": "6", "status": "ready", "pin_type": "informational", "image_url": "https://cdn.test/6.png"},
                {"id": "7", "status": "draft", "pin_type": "commercial", "daily_slot": "informational",
                 "title": "Commercial type overrides slot", "description": "Compare", "image_url": "https://cdn.test/7.png"},
                {"id": "8", "status": "draft", "pin_type": "informational", "daily_slot": "1",
                 "title": "Info with numeric slot", "description": "Save this", "image_url": "https://cdn.test/8.png"},
            ]

        report = collect_status(db)
        self.assertEqual(report["draft_count"], 6)
        self.assertEqual(report["review_ready_count"], 3)
        self.assertEqual(report["approved_ready_count"], 1)
        self.assertEqual(report["missing_image_count"], 1)
        self.assertEqual(report["missing_commercial_destination_count"], 2)
        self.assertEqual(report["missing_commercial_destination_titles"], ["Missing link", "Commercial type overrides slot"])
        pin_query = next(query for table, query in calls if table == "pinterest_pins")
        self.assertIn("limit=1000", pin_query)
        self.assertIn("daily_slot", pin_query)

    def test_pin_inventory_paginates_past_one_thousand_rows(self):
        calls = []
        first_page = [
            {"id": str(index), "status": "draft", "pin_type": "informational",
             "title": "Info", "description": "Useful", "image_url": "https://cdn.test/p.png"}
            for index in range(1000)
        ]
        second_page = [
            {"id": "1001", "status": "draft", "pin_type": "informational",
             "title": "Info", "description": "Useful", "image_url": "https://cdn.test/p.png"}
        ]

        def db(table, method="GET", payload=None, query=""):
            calls.append((table, query))
            if table == "agent_tasks":
                return []
            if "offset=0" in query:
                return first_page
            if "offset=1000" in query:
                return second_page
            return []

        report = collect_status(db)
        pin_queries = [query for table, query in calls if table == "pinterest_pins"]
        self.assertEqual(len(pin_queries), 2)
        self.assertIn("offset=0", pin_queries[0])
        self.assertIn("offset=1000", pin_queries[1])
        self.assertEqual(report["draft_count"], 1001)
        self.assertFalse(report["pins_truncated"])

    def test_pin_inventory_reports_safety_cap(self):
        def db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks":
                return []
            return [{"id": str(index), "status": "published"} for index in range(1000)]

        report = collect_status(db)
        self.assertEqual(len(report["pins"]), 10000)
        self.assertTrue(report["pins_truncated"])

    def test_empty_database_is_a_valid_status(self):
        report = collect_status(lambda *args: [])
        self.assertEqual(report["draft_count"], 0)
        self.assertEqual(report["review_ready_count"], 0)
        self.assertEqual(report["approved_ready_count"], 0)


if __name__ == "__main__":
    unittest.main()
