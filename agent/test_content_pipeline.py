import unittest
from content_pipeline import build_informational_pin_drafts, build_pin_drafts, category_checks, clean_topic

class ContentPipelineTests(unittest.TestCase):
    def test_removes_search_prefix_without_inventing_facts(self):
        self.assertEqual(clean_topic("best insulated lunch bags"), "insulated lunch bags")

    def test_default_linked_content_batch_is_five_distinct_drafts(self):
        drafts = build_pin_drafts("best walking shoes")
        self.assertEqual(len(drafts), 5)
        self.assertEqual(len({row["title"] for row in drafts}), 5)
        self.assertTrue(all(row["status"] == "draft" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))
        self.assertTrue(all(row["agent_generated"] for row in drafts))
        self.assertTrue(all(row["board_name"] == "Walking Shoes & Comfort Footwear" for row in drafts))
        self.assertTrue(all(len(row["title"]) <= 100 for row in drafts))
        self.assertTrue(all(len(row["description"]) <= 500 for row in drafts))

    def test_batch_size_can_be_increased_or_capped(self):
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=5)), 5)
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=99)), 5)
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=0)), 1)

    def test_default_informational_batch_is_two_distinct_noncommercial_drafts(self):
        drafts = build_informational_pin_drafts("walking shoes")
        self.assertEqual(len(drafts), 2)
        self.assertEqual(len({row["title"] for row in drafts}), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))
        self.assertTrue(all(row["status"] == "draft" for row in drafts))
        self.assertTrue(all(row["agent_generated"] for row in drafts))

    def test_informational_batch_can_be_zero_when_account_ratio_is_exhausted(self):
        self.assertEqual(build_informational_pin_drafts("walking shoes", max_drafts=0), [])

    def test_informational_batch_is_capped_at_three(self):
        self.assertEqual(len(build_informational_pin_drafts("walking shoes", max_drafts=3)), 3)
        self.assertEqual(len(build_informational_pin_drafts("walking shoes", max_drafts=20)), 3)

    def test_uses_category_specific_buying_criteria(self):
        bags = " ".join(row["description"] for row in build_pin_drafts("insulated lunch bags", max_drafts=5)).lower()
        shoes = " ".join(row["description"] for row in build_pin_drafts("walking shoes", max_drafts=5)).lower()
        self.assertIn("compartment layout", bags)
        self.assertIn("traction", shoes)
        self.assertNotEqual(category_checks("walking shoes"), category_checks("insulated lunch bags"))

    def test_copy_does_not_claim_unverified_ratings_or_prices(self):
        drafts = build_pin_drafts("best dog beds", max_drafts=5)
        combined = " ".join(row["title"] + " " + row["description"] for row in drafts).lower()
        for unsupported in ("4.8 stars", "five-star", "$19.99", "amazon's choice", "bestseller"):
            self.assertNotIn(unsupported, combined)

    def test_board_assignment_is_topic_matched(self):
        self.assertEqual(build_pin_drafts("best gifts for women")[0]["board_name"], "Gift Ideas for Women")
        self.assertEqual(build_pin_drafts("construction work gloves")[0]["board_name"], "Construction Gear That Works")
        self.assertEqual(build_pin_drafts("dog beds")[0]["board_name"], "Dog Beds & Pet Comfort")

if __name__ == "__main__":
    unittest.main()
