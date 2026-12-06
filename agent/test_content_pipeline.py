import unittest
from content_pipeline import build_pin_drafts, category_checks, clean_topic

class ContentPipelineTests(unittest.TestCase):
    def test_removes_search_prefix_without_inventing_facts(self):
        self.assertEqual(clean_topic("best insulated lunch bags"), "insulated lunch bags")

    def test_builds_five_distinct_drafts(self):
        drafts = build_pin_drafts("best walking shoes")
        self.assertEqual(len(drafts), 5)
        self.assertEqual(len({row["title"] for row in drafts}), 5)
        self.assertTrue(all(row["status"] == "draft" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))
        self.assertTrue(all(row["agent_generated"] for row in drafts))
        self.assertTrue(all(len(row["title"]) <= 100 for row in drafts))
        self.assertTrue(all(len(row["description"]) <= 500 for row in drafts))

    def test_uses_category_specific_buying_criteria(self):
        bags = " ".join(row["description"] for row in build_pin_drafts("insulated lunch bags")).lower()
        shoes = " ".join(row["description"] for row in build_pin_drafts("walking shoes")).lower()
        self.assertIn("compartment layout", bags)
        self.assertIn("traction", shoes)
        self.assertNotEqual(category_checks("walking shoes"), category_checks("insulated lunch bags"))

    def test_copy_does_not_claim_unverified_ratings_or_prices(self):
        drafts = build_pin_drafts("best dog beds")
        combined = " ".join(row["title"] + " " + row["description"] for row in drafts).lower()
        for unsupported in ("4.8 stars", "five-star", "$19.99", "amazon's choice", "bestseller"):
            self.assertNotIn(unsupported, combined)

if __name__ == "__main__":
    unittest.main()
