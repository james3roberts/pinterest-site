import unittest
from unittest.mock import patch

from research_sources import SEED_QUERIES, collect_google_suggestions, parse_google_approx_traffic, parse_google_suggest


class BroadResearchSourceTests(unittest.TestCase):
    def test_seed_coverage_spans_many_consumer_markets(self):
        self.assertGreaterEqual(len(SEED_QUERIES), 60)
        combined = " ".join(SEED_QUERIES).casefold()
        for market in ("baby", "automotive", "office", "music", "craft", "pet",
                       "garden", "kitchen", "travel", "technology", "sports"):
            with self.subTest(market=market):
                self.assertIn(market, combined)

    def test_seed_coverage_includes_low_ticket_everyday_purchases(self):
        lowered = {query.casefold() for query in SEED_QUERIES}
        self.assertIn("best useful products under $15", lowered)
        self.assertIn("best stocking stuffers under $10", lowered)
        self.assertIn("best phone accessories under $15", lowered)
        self.assertIn("best pet accessories under $20", lowered)
        self.assertIn("best oral care products", lowered)
        self.assertIn("best toiletries under $15", lowered)
        self.assertIn("best trash bags and liners", lowered)
        self.assertIn("best household consumables", lowered)
        self.assertIn("best useful products under $5", lowered)
        self.assertIn("best small add-on purchases", lowered)
        self.assertIn("best low cost replacement parts", lowered)

    def test_google_trends_approximate_traffic_is_parsed_safely(self):
        self.assertEqual(parse_google_approx_traffic("500+"), 500)
        self.assertEqual(parse_google_approx_traffic("20K+"), 20_000)
        self.assertEqual(parse_google_approx_traffic("1.5M+"), 1_500_000)
        self.assertEqual(parse_google_approx_traffic("1,000"), 1_000)
        self.assertIsNone(parse_google_approx_traffic("unknown"))

    def test_google_suggestions_are_normalized_and_deduplicated(self):
        payload = ["best dog beds", [
            "best dog beds for large dogs",
            " best dog beds for large dogs ",
            "washable dog beds",
            None,
        ]]
        self.assertEqual(
            parse_google_suggest(payload, "best dog beds"),
            ["best dog beds for large dogs", "washable dog beds"],
        )

    def test_one_failed_seed_does_not_cancel_other_seed_results(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return b'["best baby gear",["best baby gear","best baby stroller"]]'
        def fake_urlopen(request, timeout=8):
            if "failed+seed" in request.full_url:
                raise RuntimeError("temporary network failure")
            return Response()

        with patch("research_sources.urllib.request.urlopen", side_effect=fake_urlopen):
            rows = collect_google_suggestions(("failed seed", "best baby gear"))
        self.assertEqual([row["title"] for row in rows], ["best baby stroller"])
        self.assertEqual(rows[0]["source"], "Google Autocomplete Suggestions")


if __name__ == "__main__":
    unittest.main()
