import unittest

from research_scoring import score_term


class CommercialScoringTests(unittest.TestCase):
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
