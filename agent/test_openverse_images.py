import io
import json
import unittest

from PIL import Image
from unittest.mock import patch

import openverse_images


def result(title, license_name="cc0", source="stocksnap", creator="Photographer"):
    return {
        "title": title,
        "url": "https://cdn.example.test/photo.jpg",
        "foreign_landing_url": "https://example.test/photo",
        "license": license_name,
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "creator": creator,
        "attribution": "",
        "provider": source,
        "source": source,
        "width": 1600,
        "height": 1000,
        "tags": [{"name": "dog"}, {"name": "bed"}],
    }


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit=-1):
        return self.payload


class OpenverseImageSearchTests(unittest.TestCase):
    def setUp(self):
        openverse_images._CACHE.clear()
        openverse_images._CACHE_EXPIRES.clear()
        openverse_images._NEXT_SEARCH_AT = 0.0

    def test_accepts_relevant_commercial_licenses_and_excludes_wikimedia(self):
        payload = {"results": [
            result("Dog sleeping on a bed"),
            result("Dog sleeping on a bed", source="wikimedia"),
            result("Dog sleeping on a bed", license_name="by-nc"),
            result("Dog sleeping on a bed", license_name="by", creator=""),
        ]}
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode())) as urlopen:
            rows = openverse_images._search("dog beds")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["license"], "CC0")
        request_url = urlopen.call_args.args[0].full_url
        self.assertIn("excluded_source=wikimedia", request_url)

    def test_verified_photo_provenance_requires_license_source_and_image_urls(self):
        valid = "Photo: Dog Bed by Photographer (CC0; https://creativecommons.org/publicdomain/zero/1.0/); source https://example.test/photo; image https://cdn.example.test/photo.jpg"
        self.assertTrue(openverse_images.has_verified_photo_provenance(valid))
        self.assertFalse(openverse_images.has_verified_photo_provenance(
            "Photo: Dog Bed by Photographer (CC0; https://creativecommons.org/publicdomain/zero/1.0/); image https://cdn.example.test/photo.jpg"
        ))
        self.assertFalse(openverse_images.has_verified_photo_provenance(
            valid.replace("CC0", "BY-NC")
        ))
        self.assertFalse(openverse_images.has_verified_photo_provenance(
            valid.replace("https://example.test/photo", "http://example.test/photo")
        ))

    def test_rejects_attribution_required_license(self):
        payload = {"results": [result("Dog sleeping on a bed", license_name="by")]}
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode())):
            rows = openverse_images._search("dog beds")
        self.assertEqual(rows, [])

    def test_rejects_subject_only_match_for_multiword_product(self):
        payload = {"results": [result("White Dog", source="stocksnap")]}
        payload["results"][0]["tags"] = [{"name": "dog"}]
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode())):
            rows = openverse_images._search("dog beds")
        self.assertEqual(rows, [])

    def test_accepts_two_term_match_for_multiword_product(self):
        payload = {"results": [result("Dog Bed", source="stocksnap")]}
        payload["results"][0]["tags"] = [{"name": "pet bed"}]
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode())):
            rows = openverse_images._search("dog beds")
        self.assertEqual(len(rows), 1)

    def test_photo_variants_select_different_results_without_wrapping(self):
        photo = io.BytesIO()
        Image.new("RGB", (40, 30), (20, 40, 60)).save(photo, format="JPEG")
        rows = [
            {"image_url": "https://cdn.example.test/first.jpg", "title": "First"},
            {"image_url": "https://cdn.example.test/second.jpg", "title": "Second"},
        ]
        with patch.object(openverse_images, "_search", return_value=rows):
            with patch.object(openverse_images.urllib.request, "urlopen",
                              return_value=FakeResponse(photo.getvalue())):
                selected = openverse_images.find_openverse_photo("dog beds", variant=1)
        self.assertEqual(selected["title"], "Second")

    def test_photo_variant_does_not_reuse_when_distinct_results_are_exhausted(self):
        rows = [{"image_url": "https://cdn.example.test/first.jpg", "title": "First"}]
        with patch.object(openverse_images, "_search", return_value=rows):
            with self.assertRaises(openverse_images.OpenverseImageError):
                openverse_images.find_openverse_photo("dog beds", variant=1)

    def test_previously_used_source_is_excluded_before_photo_selection(self):
        photo = io.BytesIO()
        Image.new("RGB", (40, 30), (20, 40, 60)).save(photo, format="JPEG")
        rows = [
            {"image_url": "https://cdn.example.test/used.jpg", "source_url": "https://example.test/used", "title": "Used"},
            {"image_url": "https://cdn.example.test/new.jpg", "source_url": "https://example.test/new", "title": "New"},
        ]
        with patch.object(openverse_images, "_search", return_value=rows):
            with patch.object(openverse_images.urllib.request, "urlopen",
                              return_value=FakeResponse(photo.getvalue())):
                selected = openverse_images.find_openverse_photo(
                    "dog beds", variant=0, exclude_urls=["https://example.test/used"]
                )
        self.assertEqual(selected["title"], "New")

    def test_product_anchor_must_appear_in_image_title(self):
        self.assertFalse(
            openverse_images._has_product_anchor_in_title(
                "gifts for women", "Teacher, Occupations Women series"
            )
        )
        self.assertTrue(
            openverse_images._has_product_anchor_in_title(
                "best gifts for women under $50", "Christmas Gift"
            )
        )
        self.assertFalse(
            openverse_images._has_product_anchor_in_title("walking shoes", "Man Walking")
        )
        self.assertTrue(
            openverse_images._has_product_anchor_in_title("walking shoes", "Shoes Jeans")
        )

    def test_gift_search_expands_to_relevant_phrases_and_deduplicates(self):
        photo = io.BytesIO()
        Image.new("RGB", (40, 30), (20, 40, 60)).save(photo, format="JPEG")
        first = {"image_url": "https://cdn.example.test/christmas.jpg", "title": "Christmas Gift"}
        second = {"image_url": "https://cdn.example.test/wrapped.jpg", "title": "Wrapped Gift"}
        with patch.object(
            openverse_images, "_search",
            side_effect=[[first], [], [second], [first, second], []],
        ) as search:
            with patch.object(
                openverse_images.urllib.request, "urlopen",
                return_value=FakeResponse(photo.getvalue()),
            ):
                selected = openverse_images.find_openverse_photo("gifts for women", variant=1)
        self.assertEqual(selected["title"], "Wrapped Gift")
        self.assertEqual(search.call_count, 5)
        self.assertEqual(search.call_args_list[2].args[0], "gift box")

    def test_search_results_are_cached(self):
        payload = {"results": []}
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode())) as urlopen:
            openverse_images._search("dog beds")
            openverse_images._search("dog beds")
        urlopen.assert_called_once()


if __name__ == "__main__":
    unittest.main()


class ExpandedPinterestProductPhotoSearchTests(unittest.TestCase):
    def test_plural_product_tokens_normalize_to_product_anchors(self):
        self.assertTrue(openverse_images._has_product_anchor_in_title("glasses and sunglasses", "Sunglasses on display"))
        self.assertTrue(openverse_images._has_product_anchor_in_title("water filters", "Water Filter Pitcher"))
        self.assertTrue(openverse_images._has_product_anchor_in_title("keychains", "Leather Keychain"))
        self.assertTrue(openverse_images._has_product_anchor_in_title("candles", "Scented Candle"))

    def test_high_momentum_market_searches_expand_to_product_specific_phrases(self):
        photo = io.BytesIO()
        Image.new("RGB", (40, 30), (20, 40, 60)).save(photo, format="JPEG")
        with patch.object(openverse_images, "_search", side_effect=[[], [], [{"image_url": "https://cdn.example.test/candle.jpg", "title": "Scented Candle"}]]) as search:
            with patch.object(openverse_images.urllib.request, "urlopen", return_value=FakeResponse(photo.getvalue())):
                openverse_images.find_openverse_photo("home fragrance", variant=0)
        searched = [call.args[0] for call in search.call_args_list]
        self.assertIn("scented candles", searched)
        self.assertIn("home fragrance diffuser", searched)
