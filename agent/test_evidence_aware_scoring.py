import unittest
from datetime import datetime, timedelta, timezone

from research_scoring import score_term, score_with_evidence


class EvidenceAwareScoringTests(unittest.TestCase):
    def test_one_source_keeps_base_evidence_component(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS"}
        ])
        self.assertEqual(adjusted, score)
        self.assertEqual(details["evidence_quality_score"], 20)
        self.assertEqual(details["distinct_source_types"], 1)

    def test_distinct_source_types_add_bounded_evidence_weight(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS"},
            {"source": "Pinterest Trends API"},
            {"source": "Google Autocomplete"},
        ])
        self.assertEqual(details["evidence_quality_score"], 70)
        self.assertEqual(details["distinct_source_types"], 3)
        self.assertEqual(adjusted, round(score + 5, 1))
        self.assertEqual(details["affiliate_fit_score"], 0)

    def test_repeated_source_labels_do_not_inflate_evidence(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS"},
            {"source": "Google Trends RSS"},
            {"source": "google trends rss"},
        ])
        self.assertEqual(adjusted, score)
        self.assertEqual(details["distinct_source_types"], 1)

    def test_recent_observation_adds_freshness_weight(self):
        score, _, explanation, _ = score_term("best backpack")
        reference = datetime(2026, 12, 6, tzinfo=timezone.utc)
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS", "last_seen_at": reference.isoformat()}
        ], observed_now=reference)
        self.assertEqual(details["evidence_freshness_score"], 20)
        self.assertEqual(details["latest_observation_age_days"], 0)
        self.assertEqual(adjusted, round(score + 2, 1))

    def test_stale_observation_has_no_freshness_bonus(self):
        score, _, explanation, _ = score_term("best backpack")
        reference = datetime(2026, 12, 6, tzinfo=timezone.utc)
        stale = reference - timedelta(days=120)
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS", "last_seen_at": stale.isoformat()}
        ], observed_now=reference)
        self.assertEqual(details["evidence_freshness_score"], 0)
        self.assertEqual(adjusted, score)

    def test_future_or_invalid_dates_do_not_create_freshness_bonus(self):
        score, _, explanation, _ = score_term("best backpack")
        reference = datetime(2026, 12, 6, tzinfo=timezone.utc)
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Google Trends RSS", "last_seen_at": "not-a-date"},
            {"source": "Pinterest Trends API", "last_seen_at": (reference + timedelta(days=2)).isoformat()},
        ], observed_now=reference)
        self.assertEqual(details["evidence_freshness_score"], 0)
        self.assertIsNone(details["latest_observation_age_days"])
        self.assertEqual(adjusted, round(score + 2.5, 1))

    def test_evidence_score_has_a_hard_cap(self):
        score, _, explanation, _ = score_term("best backpack")
        evidence = [{"source": f"source-{index}"} for index in range(20)]
        adjusted, details = score_with_evidence(score, explanation, evidence)
        self.assertEqual(details["evidence_quality_score"], 80)
        self.assertEqual(adjusted, round(score + 6, 1))


if __name__ == "__main__":
    unittest.main()
