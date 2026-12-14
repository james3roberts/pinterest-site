import unittest
from product_evidence import is_amazon_host, verified_amazon_product_url


class VerifiedAmazonProductUrlTests(unittest.TestCase):
    def test_amazon_host_matching_includes_subdomains_not_lookalikes(self):
        self.assertTrue(is_amazon_host("amazon.com"))
        self.assertTrue(is_amazon_host("www.amazon.com"))
        self.assertTrue(is_amazon_host("m.amazon.com"))
        self.assertTrue(is_amazon_host("smile.amazon.com"))
        self.assertFalse(is_amazon_host("amazon.com.attacker.example"))
        self.assertFalse(is_amazon_host("notamazon.com"))
        self.assertFalse(is_amazon_host("example.com"))

    def test_accepts_verified_product_listing_with_matching_asin(self):
        row = {"asin": "B012345678", "amazon_url": "https://www.amazon.com/dp/B012345678",
               "listing_verified_at": "2026-12-11T22:00:00Z", "status": "verified"}
        self.assertEqual(verified_amazon_product_url(row), row["amazon_url"])

    def test_accepts_verified_gp_aw_d_mobile_listing(self):
        row = {"asin": "B012345678", "amazon_url": "https://www.amazon.com/gp/aw/d/B012345678?th=1",
               "listing_verified_at": "2026-12-11T22:00:00Z", "status": "verified"}
        self.assertEqual(verified_amazon_product_url(row), row["amazon_url"])

    def test_rejects_candidate_when_verification_status_was_revoked(self):
        row = {"asin": "B012345678", "amazon_url": "https://www.amazon.com/dp/B012345678",
               "listing_verified_at": "2026-12-11T22:00:00Z", "status": "researching"}
        self.assertEqual(verified_amazon_product_url(row), "")

    def test_rejects_search_results_url_even_with_verification_fields(self):
        row = {"asin": "B012345678", "amazon_url": "https://www.amazon.com/s?k=gift",
               "listing_verified_at": "2026-12-11T22:00:00Z"}
        self.assertEqual(verified_amazon_product_url(row), "")

    def test_rejects_missing_asin_or_verification_timestamp(self):
        self.assertEqual(verified_amazon_product_url({"amazon_url": "https://www.amazon.com/dp/B012345678",
            "listing_verified_at": "2026-12-11T22:00:00Z"}), "")
        self.assertEqual(verified_amazon_product_url({"asin": "B012345678",
            "amazon_url": "https://www.amazon.com/dp/B012345678"}), "")

    def test_rejects_asin_mismatch_and_non_amazon_host(self):
        self.assertEqual(verified_amazon_product_url({"asin": "B012345678",
            "amazon_url": "https://www.amazon.com/dp/B000000000",
            "listing_verified_at": "2026-12-11T22:00:00Z"}), "")
        self.assertEqual(verified_amazon_product_url({"asin": "B012345678",
            "amazon_url": "https://example.com/dp/B012345678",
            "listing_verified_at": "2026-12-11T22:00:00Z"}), "")


if __name__ == "__main__":
    unittest.main()
