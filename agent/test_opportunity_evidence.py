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
                "headline": "best backpack",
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
            "title": "best backpack",
            "source": "Pinterest Trends API",
            "url": "https://example.com/two",
            "summary": "Second source-type signal",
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
                "headline": "best backpack",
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
            "title": "best backpack",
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

    def test_repeated_signal_refreshes_last_seen_without_losing_first_seen(self):
        first_seen = "2026-11-01T00:00:00+00:00"
        prior = {
            "id": "opp-1",
            "evidence": [{
                "source": "Google Trends RSS",
                "headline": "best backpack",
                "summary": "Earlier signal",
                "source_url": "https://example.com/one",
                "observed_at": first_seen,
                "first_seen_at": first_seen,
                "last_seen_at": first_seen,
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
            "title": "best backpack",
            "source": "Google Trends RSS",
            "url": "https://example.com/one",
            "summary": "Seen again",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-5")

        update = next(
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "PATCH"
        )
        entry = update["evidence"][0]
        self.assertEqual(entry["first_seen_at"], first_seen)
        self.assertGreater(entry["last_seen_at"], first_seen)
        self.assertEqual(entry["observed_at"], entry["last_seen_at"])

    def test_first_discovery_is_scored_with_its_initial_evidence(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return []
            if table == "agent_opportunities" and method == "POST":
                return [{"id": "opp-new"}]
            if table == "agent_research_items" and method == "GET":
                return []
            return []

        signal = {
            "title": "best backpack",
            "source": "Google Trends RSS",
            "url": "https://example.com/new",
            "summary": "Initial signal",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-new")

        payload = next(
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "POST"
        )
        self.assertEqual(payload["score_explanation"]["evidence_freshness_score"], 20)
        self.assertEqual(payload["score_explanation"]["latest_observation_age_days"], 0)
        self.assertEqual(payload["evidence"][0]["first_seen_at"], payload["evidence"][0]["last_seen_at"])

    def test_near_duplicate_topic_updates_existing_opportunity_and_preserves_alias_as_evidence(self):
        calls = []
        prior = {
            "id": "opp-backpack",
            "opportunity_title": "best hiking backpacks",
            "evidence": [],
            "source_urls": [],
        }

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                if "opportunity_title=eq." in query:
                    return []
                if "niche=eq." in query:
                    return [prior]
            if table == "agent_research_items" and method == "GET":
                return []
            return []

        signal = {
            "title": "top hiking backpack guide",
            "source": "Google Trends RSS",
            "url": "https://example.com/hiking-pack",
            "summary": "Alternate wording for the same topic",
        }
        with patch.object(worker, "db", side_effect=fake_db):
            with patch.object(worker, "queue_automatic_product_scout"):
                worker.upsert_opportunity(signal, "run-alias")

        updates = [
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "PATCH"
        ]
        inserts = [
            payload for table, method, payload, _ in calls
            if table == "agent_opportunities" and method == "POST"
        ]
        self.assertEqual(len(updates), 1)
        self.assertEqual(inserts, [])
        self.assertEqual(updates[0]["opportunity_title"], "top hiking backpack guide")
        self.assertEqual(len(updates[0]["evidence"]), 1)
        self.assertEqual(updates[0]["evidence"][0]["headline"], "top hiking backpack guide")
        self.assertIn("id=eq.opp-backpack", next(
            query for table, method, _, query in calls
            if table == "agent_opportunities" and method == "PATCH"
        ))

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
            "title": "best backpack",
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
