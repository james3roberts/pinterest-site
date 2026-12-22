import unittest
from unittest.mock import patch

import verify_pinterest_connection as verify


class PinterestConnectionVerificationTests(unittest.TestCase):
    def test_collects_category_rankings_details_featured_topics_and_keywords(self):
        categories = {
            "ENGAGEMENT": [{"product_category": "DOG_BEDS"}],
            "OUTBOUND_CLICK": [{"product_category": "DOG_BEDS"}, {"product_category": "WOMENS_SHOES"}],
            "SAVE": [{"product_category": "DOG_BEDS"}],
        }
        details = [{
            "product_category": "DOG_BEDS",
            "related_searches": ["orthopedic dog bed", "washable dog bed"],
        }]
        with (
            patch.object(verify, "get_pinterest_trends_access_token", return_value="test-token"),
            patch.object(verify, "fetch_trending_product_categories",
                         side_effect=lambda region, engagement_type: categories[engagement_type]),
            patch.object(verify, "fetch_product_category_details", return_value=details) as detail_call,
            patch.object(verify, "fetch_featured_topics",
                         return_value=[{"title": "Winter outfits"}]),
            patch.object(verify, "fetch_trending_keywords",
                         return_value={"trends": [{"keyword": "gift ideas"}]}),
        ):
            report = verify.collect_live_report()

        self.assertEqual(set(report["rankings"]), {"ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"})
        self.assertEqual(report["details_count"], 1)
        self.assertEqual(report["related_searches"], ["orthopedic dog bed", "washable dog bed"])
        self.assertEqual(report["keyword_count"], 1)
        self.assertEqual(report["top_keywords"], ["gift ideas"])
        self.assertEqual(report["featured_topic_count"], 1)
        self.assertEqual(report["top_featured_topics"], ["Winter outfits"])
        self.assertIn("featured topics", report["successful_checks"])
        self.assertEqual(detail_call.call_args.args[0], ["DOG_BEDS", "WOMENS_SHOES"])

    def test_partial_endpoint_failure_does_not_discard_successful_results(self):
        with (
            patch.object(verify, "get_pinterest_trends_access_token", return_value="test-token"),
            patch.object(verify, "fetch_trending_product_categories",
                         side_effect=[RuntimeError("403 denied"), [], []]),
            patch.object(verify, "fetch_featured_topics", return_value=[]),
            patch.object(verify, "fetch_trending_keywords",
                         return_value={"trends": [{"keyword": "gift ideas"}]}),
        ):
            report = verify.collect_live_report()

        self.assertEqual(report["keyword_count"], 1)
        self.assertEqual(len(report["errors"]), 1)
        self.assertIn("growing keywords", report["successful_checks"])

    def test_all_endpoint_failures_raise_a_useful_error(self):
        with (
            patch.object(verify, "get_pinterest_trends_access_token", return_value="test-token"),
            patch.object(verify, "fetch_trending_product_categories",
                         side_effect=RuntimeError("403 denied")),
            patch.object(verify, "fetch_featured_topics",
                         side_effect=RuntimeError("401 expired")),
            patch.object(verify, "fetch_trending_keywords",
                         side_effect=RuntimeError("401 expired")),
        ):
            with self.assertRaisesRegex(RuntimeError, "No Pinterest Trends endpoint succeeded"):
                verify.collect_live_report()


if __name__ == "__main__":
    unittest.main()
