import unittest

from featured_guides import GUIDES, guide_for


class FeaturedGuideTests(unittest.TestCase):
    def test_matching(self):
        self.assertEqual(guide_for("best food storage containers non toxic")["slug"],
                         "how-to-choose-food-storage-containers")
        self.assertIsNone(guide_for("drinking glasses"))

    def test_shape(self):
        for guide in GUIDES:
            self.assertGreaterEqual(len(guide["content"]["content"]), 5)
