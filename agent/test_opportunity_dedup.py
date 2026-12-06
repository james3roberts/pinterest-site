import unittest

from opportunity_dedup import find_duplicate_opportunity, topic_similarity


class OpportunityDedupTests(unittest.TestCase):
    def test_editorial_variants_of_same_topic_match(self):
        self.assertGreaterEqual(
            topic_similarity("Best backpacks for hiking", "Top backpack hiking guide"),
            0.72,
        )

    def test_plural_and_singular_product_terms_match(self):
        self.assertGreaterEqual(topic_similarity("best work gloves", "top work glove reviews"), 0.72)

    def test_distinct_audiences_are_not_merged(self):
        self.assertLess(topic_similarity("best backpacks for men", "best backpacks for women"), 0.72)

    def test_distinct_product_types_are_not_merged(self):
        candidates = [
            {"id": "boots", "opportunity_title": "best hiking boots"},
            {"id": "shoes", "opportunity_title": "best running shoes"},
        ]
        self.assertIsNone(find_duplicate_opportunity("best hiking backpacks", candidates))

    def test_finds_best_matching_candidate_only_above_threshold(self):
        candidates = [
            {"id": "broad", "opportunity_title": "best backpacks"},
            {"id": "specific", "opportunity_title": "best hiking backpacks"},
        ]
        match = find_duplicate_opportunity("top hiking backpack guide", candidates)
        self.assertEqual(match["id"], "specific")

    def test_empty_or_generic_titles_do_not_match(self):
        self.assertIsNone(find_duplicate_opportunity("best buying guide", [
            {"id": "x", "opportunity_title": "top buying guide"},
        ]))


if __name__ == "__main__":
    unittest.main()
