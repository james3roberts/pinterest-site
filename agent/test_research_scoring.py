import unittest

from research_scoring import score_term, qualify_trend_led_market, score_with_evidence


class CommercialScoringTests(unittest.TestCase):

    def test_pinterest_shopping_category_is_retained_without_buyer_keyword(self):
        _, _, explanation, niche = score_term("Home and Decor")
        niche, updated = qualify_trend_led_market(
            "Pinterest Shopping Categories API",
            {"record_type": "pinterest_shopping_category"},
            explanation,
            niche,
        )
        self.assertEqual(niche, "Home & Decor")
        self.assertTrue(updated["qualified"])
        self.assertEqual(updated["qualification_mode"], "trend_led_market_watch")

    def test_pinterest_product_trend_can_qualify_without_best_or_buy(self):
        _, _, explanation, niche = score_term("Winter jackets")
        niche, updated = qualify_trend_led_market(
            "Pinterest Trends API",
            {"record_type": "pinterest_category_related_search"},
            explanation,
            niche,
        )
        self.assertEqual(niche, "Outdoor & Seasonal Gear")
        self.assertTrue(updated["qualified"])

    def test_non_product_or_unrecognized_trends_stay_unqualified(self):
        _, _, explanation, niche = score_term("winter weather forecast")
        niche, updated = qualify_trend_led_market(
            "Pinterest Trends API",
            {"record_type": "pinterest_trending_keyword"},
            explanation,
            niche,
        )
        self.assertIsNone(niche)
        self.assertFalse(updated["qualified"])


    def test_wide_taxonomy_recognizes_more_consumer_product_markets(self):
        cases = {
            "baby stroller": "Baby & Kids",
            "car dashcam": "Automotive & Mobility",
            "guitar accessories": "Music & Instruments",
            "best soccer balls": "Sports & Recreation",
            "garden tools": "Garden & Outdoor Living",
            "garden seeds": "Garden & Outdoor Living",
            "stickers": "Arts, Crafts & Hobbies",
            "water filters": "Food & Drink Accessories",
            "keychains": "Fashion & Accessories",
            "craft tools": "Arts, Crafts & Hobbies",
            "patio lights": "Garden & Outdoor Living",
            "vacuum cleaner": "Organization & Cleaning",
            "toothpaste": "Beauty & Personal Care",
            "toothbrush": "Beauty & Personal Care",
            "deodorant": "Beauty & Personal Care",
            "trash bags": "Household & Cleaning",
            "sponges": "Household & Cleaning",
            "paper towels": "Home & Decor",
        }
        for query, expected_category in cases.items():
            with self.subTest(query=query):
                _, _, explanation, niche = score_term(query)
                niche, updated = qualify_trend_led_market(
                    "Pinterest Trends API",
                    {"record_type": "pinterest_trending_keyword"},
                    explanation,
                    niche,
                )
                self.assertEqual(niche, expected_category)
                self.assertTrue(updated["qualified"])


    def test_trend_led_product_market_does_not_require_buyer_words(self):
        _, _, explanation, niche = score_term("soccer balls")
        self.assertIsNone(niche)
        promoted, updated = qualify_trend_led_market(
            "Pinterest Trends API",
            {"record_type": "pinterest_trending_keyword"},
            explanation,
            niche,
        )
        self.assertEqual(promoted, "Sports & Recreation")
        self.assertTrue(updated["qualified"])


    def test_garden_tools_is_a_trend_led_product_market(self):
        _, _, explanation, niche = score_term("garden tools")
        promoted, updated = qualify_trend_led_market(
            "Pinterest Trends API",
            {"record_type": "pinterest_trending_keyword"},
            explanation,
            niche,
        )
        self.assertEqual(promoted, "Garden & Outdoor Living")
        self.assertTrue(updated["qualified"])


    def test_pinterest_category_outbound_click_momentum_increases_market_score(self):
        evidence = [{
            "source": "Pinterest Shopping Categories API",
            "metadata": {
                "record_type": "pinterest_shopping_category",
                "metrics": {"OUTBOUND_CLICK": {"pct_change_mom": 40}},
            },
        }]
        score, explanation = score_with_evidence(50, {}, evidence)
        self.assertEqual(explanation["pinterest_category_outbound_click_mom_pct"], 40)
        self.assertEqual(explanation["pinterest_outbound_click_evidence_count"], 1)
        self.assertEqual(explanation["pinterest_outbound_click_score"], 2)
        self.assertGreater(score, 50)

    def test_pinterest_related_search_uses_parent_category_outbound_click_metrics(self):
        evidence = [{
            "source": "Pinterest Trends API",
            "metadata": {
                "record_type": "pinterest_category_related_search",
                "parent_product_category": "FOOD_STORAGE_SUPPLIES",
                "category_metrics": {
                    "OUTBOUND_CLICK": {"pct_change_mom": 28},
                    "ENGAGEMENT": {"pct_change_mom": 12},
                },
            },
        }]
        score, explanation = score_with_evidence(50, {}, evidence)
        self.assertEqual(explanation["pinterest_category_outbound_click_mom_pct"], 28)
        self.assertEqual(explanation["pinterest_outbound_click_evidence_count"], 1)
        self.assertEqual(explanation["pinterest_outbound_click_score"], 1.4)
        self.assertGreater(score, 50)

    def test_unrelated_or_pin_level_evidence_does_not_get_category_click_bonus(self):
        evidence = [{
            "source": "Pinterest Trends API",
            "metadata": {
                "record_type": "pinterest_trending_keyword",
                "metrics": {"OUTBOUND_CLICK": {"pct_change_mom": 90}},
            },
        }]
        score, explanation = score_with_evidence(50, {}, evidence)
        self.assertIsNone(explanation["pinterest_category_outbound_click_mom_pct"])
        self.assertEqual(explanation["pinterest_outbound_click_score"], 0)
        self.assertEqual(score, 50)

    def test_repeated_google_traffic_points_produce_a_trend_direction(self):
        evidence = [{
            "source": "Google Trends RSS",
            "observed_at": "2026-12-19T12:00:00+00:00",
            "metadata": {
                "record_type": "google_trending_topic",
                "approx_traffic": 3000,
                "time_series": {
                    "2026-12-17T12:00:00+00:00": 1000,
                    "2026-12-18T12:00:00+00:00": 1800,
                    "2026-12-19T12:00:00+00:00": 3000,
                },
            },
        }]
        score, explanation = score_with_evidence(50, {}, evidence)
        self.assertEqual(explanation["trend_direction"], "rising")
        self.assertEqual(explanation["trend_series_points"], 3)
        self.assertGreater(score, 50)

    def test_google_trends_product_spike_can_qualify_without_buyer_words(self):
        _, _, explanation, niche = score_term("dog beds")
        promoted, updated = qualify_trend_led_market(
            "Google Trends RSS", {}, explanation, niche,
        )
        self.assertEqual(promoted, "Pets")
        self.assertTrue(updated["qualified"])
        self.assertIn("Google or Pinterest trend signal", updated["qualification_reason"])

    def test_shopping_queries_qualify(self):
        for query in ("best walking shoes", "best dog beds", "headphones review", "affordable kitchen blender"):
            with self.subTest(query=query):
                score, _, explanation, niche = score_term(query)
                self.assertIsNotNone(niche)
                self.assertTrue(explanation["qualified"])
                self.assertGreaterEqual(explanation["buyer_intent_score"], 25)
                self.assertGreater(score, 0)

    def test_category_interest_alone_does_not_qualify(self):
        for query in ("winter jackets", "dog beds", "kitchen gadgets"):
            with self.subTest(query=query):
                _, _, explanation, niche = score_term(query)
                self.assertIsNone(niche)
                self.assertFalse(explanation["qualified"])

    def test_sports_and_broadcast_noise_is_blocked(self):
        for query in ("where to watch Green Bay Packers vs Saints", "sun bowl", "suns vs rockets"):
            with self.subTest(query=query):
                _, _, explanation, niche = score_term(query)
                self.assertIsNone(niche)
                self.assertFalse(explanation["qualified"])

    def test_gift_search_is_commercial_but_not_a_claim_of_affiliate_fit(self):
        _, _, explanation, niche = score_term("gift ideas for dog lovers")
        self.assertIsNotNone(niche)
        self.assertEqual(explanation["affiliate_fit_score"], 0)
        self.assertEqual(explanation["affiliate_route_status"], "unverified")

    def test_sports_merchandise_buying_intent_is_allowed(self):
        for query in ("best football jerseys", "best gifts for football fans"):
            with self.subTest(query=query):
                _, _, explanation, niche = score_term(query)
                self.assertIsNotNone(niche)
                self.assertTrue(explanation["qualified"])

    def test_watch_alone_is_not_a_fashion_product(self):
        _, _, explanation, niche = score_term("where to watch the game today")
        self.assertIsNone(niche)
        self.assertFalse(explanation["qualified"])


if __name__ == "__main__":
    unittest.main()
