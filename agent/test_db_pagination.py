import unittest
from unittest.mock import patch

import worker


class SupabasePaginationTests(unittest.TestCase):
    def test_db_all_reads_multiple_pages_and_removes_existing_limit_offset(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if "offset=0" in query:
                return [{"id": "one"}, {"id": "two"}]
            if "offset=2" in query:
                return [{"id": "three"}, {"id": "four"}]
            if "offset=4" in query:
                return [{"id": "five"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db):
            rows = worker.db_all(
                "agent_opportunities",
                "select=id&status=eq.approved&limit=5000&offset=2000",
                page_size=2,
                max_rows=10,
            )

        self.assertEqual([row["id"] for row in rows], ["one", "two", "three", "four", "five"])
        self.assertEqual(len(calls), 3)
        self.assertTrue(all("limit=2" in call[3] for call in calls))
        self.assertTrue(all("status=eq.approved" in call[3] for call in calls))
        self.assertFalse(any("limit=5000" in call[3] or "offset=2000" in call[3] for call in calls))

    def test_db_all_stops_at_configured_safety_ceiling(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append(query)
            return [{"id": str(len(calls))}, {"id": str(len(calls) + 1)}]

        with patch.object(worker, "db", side_effect=fake_db):
            rows = worker.db_all("pinterest_pins", "select=id", page_size=2, max_rows=4)

        self.assertEqual(len(rows), 4)
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
