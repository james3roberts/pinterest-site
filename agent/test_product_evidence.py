import unittest

from product_evidence import opportunity_source_fields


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


if __name__ == "__main__":
    unittest.main()
