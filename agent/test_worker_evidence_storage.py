import unittest

import worker


class OpportunityEvidenceStorageTests(unittest.TestCase):
    def test_trend_evidence_keeps_scoring_fields_and_bounds_history(self):
        metadata = {
            "record_type": "pinterest_trending_keyword",
            "metrics": {"pct_growth_mom": 4.5},
            "metrics_highlights": {"pct_growth_wow": 2.0},
            "time_series": {f"2026-{index:02d}": index for index in range(1, 31)},
            "predicted_time_series": {"future": 100},
            "demographics": {"gender": {"female": 80}},
            "unneeded_large_payload": "x" * 10000,
        }
        compact = worker.compact_evidence_metadata(metadata)
        self.assertEqual(compact["record_type"], "pinterest_trending_keyword")
        self.assertEqual(compact["metrics"]["pct_growth_mom"], 4.5)
        self.assertEqual(compact["metrics_highlights"]["pct_growth_wow"], 2.0)
        self.assertEqual(len(compact["time_series"]), 24)
        self.assertNotIn("predicted_time_series", compact)
        self.assertNotIn("demographics", compact)
        self.assertNotIn("unneeded_large_payload", compact)

    def test_invalid_metadata_is_stored_as_an_empty_object(self):
        self.assertEqual(worker.compact_evidence_metadata(None), {})
        self.assertEqual(worker.compact_evidence_metadata("not a dict"), {})


if __name__ == "__main__":
    unittest.main()
