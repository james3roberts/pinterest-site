"""Regression tests for the read-only market selection audit."""
from __future__ import annotations

import unittest

from market_selection_report import collect_report


class MarketSelectionReportTests(unittest.TestCase):
    def test_latest_scan_list_is_normalized_and_used_for_research_lookup(self):
        scan = {
            "id": "scan-123",
            "status": "completed",
            "created_at": "2026-12-20T14:24:35Z",
            "summary": "Saved Pinterest category signals",
            "metrics": {"shopping_categories": 51},
        }
        research_queries = []

        def db_all(table, query, max_rows=10000):
            if table == "agent_research_items":
                research_queries.append(query)
                return [{"headline": "Tools", "metadata": {"record_type": "pinterest_shopping_category"}}]
            return []

        def db_call(table, method, payload, query):
            if table == "agent_research_runs":
                return [scan]
            return []

        report = collect_report(db_all, db_call, family_limit=25)

        self.assertEqual(report["latest_scan"], scan)
        self.assertEqual(len(report["pinterest_items"]), 1)
        self.assertIn("run_id=eq.scan-123", research_queries[0])

    def test_empty_latest_scan_list_is_supported(self):
        def db_all(table, query, max_rows=10000):
            return []

        def db_call(table, method, payload, query):
            return []

        report = collect_report(db_all, db_call, family_limit=25)

        self.assertIsNone(report["latest_scan"])
        self.assertEqual(report["pinterest_items"], [])


if __name__ == "__main__":
    unittest.main()
