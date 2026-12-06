import os
import unittest
from unittest.mock import patch

from pinterest_trends import (
    PinterestAPIError,
    fetch_trending_keywords,
    to_research_items,
)


class PinterestTrendsTests(unittest.TestCase):
    def test_requires_access_token(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(PinterestAPIError, "PINTEREST_ACCESS_TOKEN"):
                fetch_trending_keywords()

    def test_builds_documented_keyword_trends_request(self):
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch("pinterest_trends._request_json", return_value={"trends": []}) as request:
                fetch_trending_keywords(
                    region="US",
                    trend_type="growing",
                    limit=25,
                    interests=["BEAUTY", "FASHION"],
                    genders=["FEMALE"],
                    ages=["25-34"],
                )
        url = request.call_args.args[0]
        self.assertIn("/trends/keywords/US/top/growing?", url)
        self.assertIn("limit=25", url)
        self.assertIn("interests=BEAUTY%2CFASHION", url)
        self.assertIn("genders=FEMALE", url)
        self.assertIn("ages=25-34", url)
        self.assertEqual(request.call_args.args[1], "test-token")

    def test_rejects_more_than_documented_limit(self):
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with self.assertRaisesRegex(ValueError, "between 1 and 50"):
                fetch_trending_keywords(limit=51)

    def test_maps_keyword_growth_and_relative_interest_without_claiming_sales(self):
        result = to_research_items({
            "trends": [{
                "keyword": "summer nails",
                "pct_growth_wow": 30,
                "pct_growth_mom": 100,
                "pct_growth_yoy": 10,
                "time_series": {"2026-11-30": 80},
            }]
        })
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertEqual(item["title"], "summer nails")
        self.assertEqual(item["source"], "Pinterest Trends API")
        self.assertEqual(item["metadata"]["metrics"]["pct_growth_mom"], 100)
        self.assertIn("not absolute", item["metadata"]["measurement_note"])
        self.assertIn("not absolute", item["metadata"]["measurement_note"])


if __name__ == "__main__":
    unittest.main()
