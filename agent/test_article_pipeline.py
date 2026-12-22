import unittest
from article_pipeline import build_article_draft


class ArticlePipelineTests(unittest.TestCase):
    def test_creates_private_draft_with_unique_candidate_slug(self):
        row = build_article_draft("insulated lunch bags", "12345678-abcd", "opp-1")
        self.assertEqual(row["status"], "draft")
        self.assertTrue(row["agent_generated"])
        self.assertIn("guide-12345678", row["slug"])
        self.assertEqual(row["product_candidate_id"], "12345678-abcd")
        self.assertEqual(row["opportunity_id"], "opp-1")

    def test_content_is_valid_tiptap_document(self):
        row = build_article_draft("walking shoes", "candidate-2")
        content = row["content"]
        self.assertEqual(content["type"], "doc")
        self.assertGreater(len(content["content"]), 10)
        self.assertTrue(all(node.get("type") for node in content["content"]))
        self.assertTrue(any(node["type"] == "bulletList" for node in content["content"]))

    def test_does_not_invent_product_specific_facts_or_affiliate_links(self):
        row = build_article_draft("dog beds", "candidate-3")
        rendered_text = " ".join(
            part.get("text", "")
            for node in row["content"]["content"]
            for part in node.get("content", [])
            if part.get("type") == "text"
        ).lower()
        self.assertIn("not a review or endorsement", rendered_text)
        self.assertIn("has not verified individual listings", rendered_text)
        self.assertNotIn("$19.99", rendered_text)
        self.assertNotIn("4.8 stars", rendered_text)
        self.assertNotIn("amazon", rendered_text)


if __name__ == "__main__":
    unittest.main()


class OpportunityGuideTests(unittest.TestCase):
    def test_builds_published_guide_without_product_candidate_dependency(self):
        from article_pipeline import build_opportunity_article_draft
        row = build_opportunity_article_draft("small space storage", "12345678-abcd")
        self.assertEqual(row["status"], "published")
        self.assertTrue(row["agent_generated"])
        self.assertIsNone(row["product_candidate_id"])
        self.assertEqual(row["opportunity_id"], "12345678-abcd")
        self.assertIn("guide-12345678", row["slug"])
        self.assertGreater(len(row["content"]["content"]), 10)

    def test_opportunity_guide_keeps_product_claims_out(self):
        from article_pipeline import build_opportunity_article_draft
        row = build_opportunity_article_draft("dog beds", "candidate-free-id")
        rendered = " ".join(
            part.get("text", "")
            for node in row["content"]["content"]
            for part in node.get("content", [])
            if part.get("type") == "text"
        ).lower()
        self.assertIn("not a review or endorsement", rendered)
        self.assertNotIn("$19.99", rendered)
        self.assertNotIn("4.8 stars", rendered)
