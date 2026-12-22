import os
import unittest
from unittest.mock import patch

from pinterest_trends import (
    PinterestAPIError,
    fetch_trending_keywords,
    to_research_items,
    to_product_category_items,
    fetch_featured_topics,
    to_featured_topic_items,
)
from product_evidence import should_auto_scout
from research_scoring import score_term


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

    def test_expands_shopping_category_related_searches_into_product_leads(self):
        categories = [
            [
                {
                    "product_category": "DOG_BEDS",
                    "pinterest_product_category_id": 101,
                    "engagement_type": "ENGAGEMENT",
                    "pct_change_mom": 12,
                    "percent_relative_volume": 80,
                    "verticals": ["PETS"],
                }
            ],
            [
                {
                    "product_category": "DOG_BEDS",
                    "pinterest_product_category_id": 101,
                    "engagement_type": "OUTBOUND_CLICK",
                    "pct_change_mom": 24,
                    "percent_relative_volume": 90,
                    "verticals": ["PETS"],
                }
            ],
            [
                {
                    "product_category": "DOG_BEDS",
                    "pinterest_product_category_id": 101,
                    "engagement_type": "SAVE",
                    "pct_change_mom": 8,
                    "percent_relative_volume": 70,
                    "verticals": ["PETS"],
                }
            ],
        ]
        details = [{
            "product_category": "DOG_BEDS",
            "related_searches": ["best dog beds", "orthopedic dog beds", "best dog beds"],
            "metrics_highlights": {"outbound_clicks": {"pct_change_mom": 24}},
            "demographics": {"gender": {"female": 60, "male": 40}},
        }]

        items = to_product_category_items(categories, details, region="US")
        related = [item for item in items if item["metadata"]["record_type"] == "pinterest_category_related_search"]

        self.assertEqual(len(related), 2)
        self.assertEqual(related[0]["title"], "best dog beds")
        self.assertEqual(related[0]["source"], "Pinterest Trends API")
        self.assertEqual(related[0]["metadata"]["parent_product_category"], "DOG_BEDS")
        self.assertEqual(related[0]["metadata"]["category_metrics"]["OUTBOUND_CLICK"]["pct_change_mom"], 24)
        self.assertIn("category-level", related[0]["metadata"]["measurement_note"])

        score, _, explanation, niche = score_term(related[0]["title"])
        self.assertIsNotNone(niche)
        self.assertTrue(explanation["qualified"])
        self.assertTrue(should_auto_scout(score, related[0]["source"], enabled=True))

    def test_related_searches_without_product_intent_do_not_qualify_automatically(self):
        items = to_product_category_items(
            [[{
                "product_category": "DOG_BEDS",
                "engagement_type": "OUTBOUND_CLICK",
                "pct_change_mom": 24,
            }]],
            [{"product_category": "DOG_BEDS", "related_searches": ["dog beds for arthritis"]}],
        )
        related = next(item for item in items if item["metadata"]["record_type"] == "pinterest_category_related_search")
        score, _, explanation, niche = score_term(related["title"])
        self.assertIsNone(niche)
        self.assertFalse(explanation["qualified"])
        self.assertFalse(should_auto_scout(score, related["source"], enabled=True))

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



class PinterestFeaturedTopicsTests(unittest.TestCase):
    def test_featured_topics_endpoint_uses_documented_market_and_interest(self):
        rows = [{"title": "Gift Ideas", "related_searches": ["gifts for men"]}]
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch("pinterest_trends._request_json", return_value=rows) as request:
                result = fetch_featured_topics(region="US", interest="ALL")
        self.assertIn("/trends/topics/featured?", request.call_args.args[0])
        self.assertIn("region=US", request.call_args.args[0])
        self.assertIn("interest=ALL", request.call_args.args[0])
        self.assertEqual(result, rows)

    def test_featured_topics_unwraps_documented_market_envelope(self):
        response = [{
            "interest": "ALL",
            "market": "US",
            "trends": [
                {"id": "topic-1", "title": "Gift Ideas", "related_searches": ["gifts for men"]},
                {"id": "topic-2", "title": "Pets", "related_searches": ["dog beds"]},
            ],
        }]
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch("pinterest_trends._request_json", return_value=response):
                result = fetch_featured_topics(region="US", interest="ALL")
        self.assertEqual([row["title"] for row in result], ["Gift Ideas", "Pets"])

    def test_featured_topics_expand_related_searches_with_provenance(self):
        rows = [
            {"id": "topic-1", "title": "Holiday Gift Ideas", "percent_growth_mom": 35,
             "related_interests": ["Shopping"],
             "related_searches": ["best gifts for men", "best dog beds", "best gifts for men"]},
            {"id": "topic-2", "title": "Pets", "related_searches": ["best dog beds", "orthopedic dog beds"]},
        ]
        items = to_featured_topic_items(rows, region="US", interest="ALL")
        topics = [x for x in items if x["metadata"]["record_type"] == "pinterest_featured_topic"]
        leads = [x for x in items if x["metadata"]["record_type"] == "pinterest_featured_related_search"]
        self.assertEqual(len(topics), 2)
        self.assertEqual([x["title"] for x in leads], ["best gifts for men", "best dog beds", "orthopedic dog beds"])
        self.assertEqual(leads[0]["metadata"]["parent_featured_topic"], "Holiday Gift Ideas")
        self.assertEqual(leads[0]["metadata"]["parent_topic_growth_mom"], 35)
        self.assertIn("not product-level", leads[0]["metadata"]["measurement_note"])

    def test_featured_topic_interest_is_validated(self):
        with self.assertRaisesRegex(ValueError, "supported Pinterest"):
            fetch_featured_topics(interest="SPORTS")


if __name__ == "__main__":
    unittest.main()
