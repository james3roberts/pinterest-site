import unittest

from product_evidence import opportunity_source_fields, should_auto_scout


class OpportunitySourceFieldsTests(unittest.TestCase):
    def test_preserves_exact_research_item_link_and_provenance(self):
        fields = opportunity_source_fields(
            {"id": "opp-1", "niche": "Kitchen", "score": 48.5, "opportunity_title": "best air fryers"},
            {
                "id": "signal-9",
                "source_name": "Google Trends RSS",
                "source_url": "https://trends.google.com/example",
                "headline": "best air fryers",
                "observed_at": "2026-12-06T12:00:00Z",
            },
        )
        self.assertEqual(fields["research_item_id"], "signal-9")
        self.assertIn("Google Trends RSS", fields["research_notes"])
        self.assertIn("https://trends.google.com/example", fields["research_notes"])
        self.assertIn("not listing verification", fields["research_notes"])

    def test_missing_signal_keeps_candidate_as_unverified_search_lead(self):
        fields = opportunity_source_fields(
            {"niche": "Kitchen", "score": 48.5},
            None,
        )
        self.assertNotIn("research_item_id", fields)
        self.assertIn("search lead only", fields["research_notes"])
        self.assertIn("unverified", fields["research_notes"])


class AutomaticScoutEvidenceTests(unittest.TestCase):
    def test_trend_sources_can_trigger_automatic_scout_at_threshold(self):
        self.assertTrue(should_auto_scout(35, "Google Trends RSS"))
        self.assertTrue(should_auto_scout(62.5, "Pinterest Trends API"))

    def test_autocomplete_is_discovery_only_not_an_automatic_scout_trigger(self):
        self.assertFalse(should_auto_scout(90, "Google Autocomplete Suggestions"))

    def test_unknown_sources_and_low_scores_require_manual_review(self):
        self.assertFalse(should_auto_scout(80, "Unreviewed New Source"))
        self.assertFalse(should_auto_scout(34.9, "Google Trends RSS"))
        self.assertFalse(should_auto_scout("not-a-score", "Google Trends RSS"))


if __name__ == "__main__":
    unittest.main()


class RenderRetryTests(unittest.TestCase):
    def test_retries_transient_render_failures_twice(self):
        from product_evidence import next_render_attempt

        status, payload = next_render_attempt({"candidate_id": "candidate-1"})
        self.assertEqual(status, "pending")
        self.assertEqual(payload["retry_count"], 1)
        status, payload = next_render_attempt(payload)
        self.assertEqual(status, "pending")
        self.assertEqual(payload["retry_count"], 2)

    def test_stops_after_retry_limit_and_preserves_task_input(self):
        from product_evidence import next_render_attempt

        original = {"candidate_id": "candidate-1", "retry_count": 2}
        status, payload = next_render_attempt(original)
        self.assertEqual(status, "failed")
        self.assertEqual(payload, original)
