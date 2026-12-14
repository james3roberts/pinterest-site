import os
import unittest
from unittest.mock import patch

from pinterest_trends import (
    fetch_trending_product_categories,
    fetch_product_category_details,
    to_product_category_items,
)


class PinterestShoppingCategoryTests(unittest.TestCase):
    def test_category_endpoint_requests_selected_metric_and_filters(self):
        rows = [{
            "product_category": "DOG_BEDS",
            "pinterest_product_category_id": 123,
            "engagement_type": "OUTBOUND_CLICK",
            "pct_change_mom": 42,
            "percent_relative_volume": 81,
            "verticals": ["PETS"],
        }]
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch("pinterest_trends._request_json", return_value=rows) as request:
                result = fetch_trending_product_categories(
                    region="US",
                    engagement_type="OUTBOUND_CLICK",
                    verticals=["PETS", "HOME"],
                    ages=["25-34"],
                    genders=["FEMALE"],
                )
        url = request.call_args.args[0]
        self.assertIn("/trends/product_categories/trending?", url)
        self.assertIn("engagement_type=OUTBOUND_CLICK", url)
        self.assertIn("verticals=PETS", url)
        self.assertIn("verticals=HOME", url)
        self.assertIn("ages=25-34", url)
        self.assertIn("genders=FEMALE", url)
        self.assertEqual(request.call_args.args[1], "test-token")
        self.assertEqual(result, rows)

    def test_details_endpoint_caps_category_batch_at_twenty(self):
        categories = [f"CATEGORY_{i}" for i in range(25)]
        with patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "test-token"}):
            with patch("pinterest_trends._request_json", return_value=[]) as request:
                fetch_product_category_details(categories)
        url = request.call_args.args[0]
        self.assertIn("/trends/product_categories/details?", url)
        self.assertEqual(url.count("product_categories="), 20)
        self.assertIn("lookback_window=365", url)

    def test_combines_metrics_and_category_details_without_claiming_sales(self):
        engagement = [{
            "product_category": "DOG_BEDS",
            "pinterest_product_category_id": 123,
            "engagement_type": "ENGAGEMENT",
            "pct_change_mom": 18,
            "percent_relative_volume": 75,
            "verticals": ["PETS"],
        }]
        outbound = [{
            "product_category": "DOG_BEDS",
            "pinterest_product_category_id": 123,
            "engagement_type": "OUTBOUND_CLICK",
            "pct_change_mom": 42,
            "percent_relative_volume": 90,
            "verticals": ["PETS"],
        }]
        saves = [{
            "product_category": "DOG_BEDS",
            "pinterest_product_category_id": 123,
            "engagement_type": "SAVE",
            "pct_change_mom": 25,
            "percent_relative_volume": 82,
            "verticals": ["PETS"],
        }]
        details = [{
            "product_category": "DOG_BEDS",
            "demographics": {"gender": {"female": 70, "male": 30}},
            "related_searches": ["orthopedic dog bed", "washable dog bed"],
            "metrics_highlights": {"outbound_clicks": {"pct_change_mom": 42}},
            "time_series": {"2026-12-01": 70},
            "predicted_time_series": {"2026-12-08": 75},
            "has_prediction": True,
        }]
        items = to_product_category_items([engagement, outbound, saves], details)
        self.assertEqual(len(items), 3)
        item = items[0]
        related = items[1:]
        self.assertEqual([row["title"] for row in related], ["orthopedic dog bed", "washable dog bed"])
        self.assertTrue(all(row["source"] == "Pinterest Trends API" for row in related))
        self.assertTrue(all(row["metadata"]["record_type"] == "pinterest_category_related_search" for row in related))
        self.assertEqual(item["title"], "Dog Beds")
        self.assertEqual(item["metadata"]["metrics"]["OUTBOUND_CLICK"]["pct_change_mom"], 42)
        self.assertEqual(item["metadata"]["demographics"]["gender"]["female"], 70)
        self.assertIn("orthopedic dog bed", item["summary"])
        self.assertFalse(item["metadata"]["qualified"])
        self.assertIn("not confirmed purchases", item["metadata"]["measurement_note"])


if __name__ == "__main__":
    unittest.main()
