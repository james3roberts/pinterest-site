import unittest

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

    def test_evidence_score_has_a_hard_cap(self):
        score, _, explanation, _ = score_term("best backpack")
        evidence = [{"source": f"source-{index}"} for index in range(20)]
        adjusted, details = score_with_evidence(score, explanation, evidence)
        self.assertEqual(details["evidence_quality_score"], 80)
        self.assertEqual(adjusted, round(score + 6, 1))


if __name__ == "__main__":
    unittest.main()
