import unittest
from datetime import datetime, timedelta, timezone

from research_scoring import score_term, score_with_evidence


class EvidenceAwareScoringTests(unittest.TestCase):

    def test_consistent_modest_growth_receives_a_positive_trend_score(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Trends API",
            "metadata": {
                "metrics": {"pct_growth_mom": 2.0},
                "time_series": {"2026-01": 10, "2026-02": 11, "2026-03": 12, "2026-04": 13},
            },
        }])
        self.assertEqual(details["trend_direction"], "rising")
        self.assertEqual(details["average_observed_growth_pct"], 2.0)
        self.assertGreater(details["trend_consistency_score"], 0)
        self.assertGreater(adjusted, score)

    def test_declining_series_reduces_priority_without_archiving_market(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Trends API",
            "metadata": {
                "metrics": {"pct_growth_mom": -40.0},
                "time_series": {"2026-01": 20, "2026-02": 18, "2026-03": 16, "2026-04": 14},
            },
        }])
        self.assertEqual(details["trend_direction"], "declining")
        self.assertLess(details["trend_score_adjustment"], 0)
        self.assertLess(adjusted, score)

    def test_growth_metrics_are_optional_and_do_not_create_a_threshold_gate(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Shopping Categories API",
            "metadata": {"metrics": {"ENGAGEMENT": {"pct_change_mom": 1.5}}},
        }])
        self.assertEqual(details["average_observed_growth_pct"], 1.5)
        self.assertEqual(details["trend_direction"], "rising")
        self.assertGreater(adjusted, score)


    def test_featured_topic_growth_at_metadata_root_is_used(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Featured Topics API",
            "metadata": {"percent_growth_mom": 3.5},
        }])
        self.assertEqual(details["average_observed_growth_pct"], 3.5)
        self.assertEqual(details["trend_direction"], "rising")
        self.assertGreater(adjusted, score)

    def test_independent_market_series_are_not_joined_into_one_fake_trend(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [
            {"source": "Pinterest Trends API", "metadata": {
                "time_series": {"2026-01": 1, "2026-02": 2, "2026-03": 3},
            }},
            {"source": "Pinterest Trends API", "metadata": {
                "time_series": {"2026-01": 100, "2026-02": 99, "2026-03": 98},
            }},
        ])
        self.assertEqual(details["trend_direction"], "mixed")
        self.assertEqual(details["positive_period_ratio"], 0.5)
        self.assertEqual(details["trend_series_points"], 6)
        self.assertEqual(details["trend_score_adjustment"], 0)
        self.assertEqual(adjusted, score)


    def test_flat_time_series_is_classified_as_stable_not_declining(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Shopping Categories API",
            "metadata": {"time_series": {
                "2026-01": 30, "2026-02": 30, "2026-03": 30, "2026-04": 30,
            }},
        }])
        self.assertEqual(details["trend_direction"], "stable")
        self.assertEqual(details["trend_acceleration"], "steady")
        self.assertEqual(details["trend_score_adjustment"], 0)
        self.assertEqual(adjusted, score)

    def test_accelerating_market_receives_a_bounded_acceleration_bonus(self):
        score, _, explanation, _ = score_term("best backpack")
        adjusted, details = score_with_evidence(score, explanation, [{
            "source": "Pinterest Trends API",
            "metadata": {"time_series": {
                "2026-01": 1, "2026-02": 2, "2026-03": 4, "2026-04": 7,
            }},
        }])
        self.assertEqual(details["trend_direction"], "rising")
        self.assertEqual(details["trend_acceleration"], "accelerating")
        self.assertGreater(details["trend_acceleration_score"], 0)
        self.assertGreater(adjusted, score)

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
