import unittest
from unittest.mock import patch

import worker


class OpportunityEvidenceTests(unittest.TestCase):
    def test_existing_opportunity_preserves_distinct_source_evidence(self):
        calls = []
        prior = {
            "id": "opp-1",
            "evidence": [{
                "source": "Google Trends RSS",
                "headline": "best insulated lunch bags",
                "summary": "Earlier signal",
                "source_url": "https://example.com/one",
                "observed_at": "2026-12-01T00:00:00+00:00",
            }],
            "source_urls": ["https://example.com/one"],
        }

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [prior]
            if table == "agent_research_items" and method == "GET":
                return [{"id": "signal-1"}]
            return []

        signal = {
            "title": "best insulated lunch bags",
            "source": "Pinterest Trends API",
            "url": "https://example.com/two",
            "summary": "Independent second signal",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-2")

        update = next(
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "PATCH"
        )
        self.assertEqual(len(update["evidence"]), 2)
        self.assertEqual(
            {entry["source"] for entry in update["evidence"]},
            {"Google Trends RSS", "Pinterest Trends API"},
        )
        self.assertEqual(len(update["source_urls"]), 2)

    def test_repeated_signal_does_not_duplicate_evidence_or_source_url(self):
        prior = {
            "id": "opp-1",
            "evidence": [{
                "source": "Google Trends RSS",
                "headline": "best insulated lunch bags",
                "summary": "Earlier signal",
                "source_url": "https://example.com/one",
                "observed_at": "2026-12-01T00:00:00+00:00",
            }],
            "source_urls": ["https://example.com/one"],
        }
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [prior]
            if table == "agent_research_items" and method == "GET":
                return [{"id": "signal-1"}]
            return []

        signal = {
            "title": "best insulated lunch bags",
            "source": "Google Trends RSS",
            "url": "https://example.com/one",
            "summary": "Updated summary",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-3")

        update = next(
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "PATCH"
        )
        self.assertEqual(len(update["evidence"]), 1)
        self.assertEqual(len(update["source_urls"]), 1)

    def test_evidence_history_is_bounded(self):
        prior = {
            "id": "opp-1",
            "evidence": [
                {"source": "source", "headline": f"old {i}", "source_url": f"https://example.com/{i}"}
                for i in range(35)
            ],
            "source_urls": [f"https://example.com/{i}" for i in range(55)],
        }
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [prior]
            if table == "agent_research_items" and method == "GET":
                return [{"id": "signal-1"}]
            return []

        signal = {
            "title": "best insulated lunch bags",
            "source": "Pinterest Trends API",
            "url": "https://example.com/new",
            "summary": "New signal",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-4")

        update = next(
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "PATCH"
        )
        self.assertEqual(len(update["evidence"]), 30)
        self.assertEqual(len(update["source_urls"]), 50)


if __name__ == "__main__":
    unittest.main()
