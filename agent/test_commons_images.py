import json
import unittest
from unittest.mock import patch

import commons_images


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit=-1):
        return self.payload


def file_page(title, license_name, description, attribution_required="false", restrictions=""):
    return {
        "title": title,
        "imageinfo": [{
            "thumburl": "https://upload.wikimedia.org/example/photo.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/" + title.replace(" ", "_"),
            "mime": "image/jpeg",
            "width": 1600,
            "height": 1000,
            "extmetadata": {
                "LicenseShortName": {"value": license_name},
                "LicenseUrl": {"value": "https://creativecommons.org/publicdomain/zero/1.0/"},
                "Artist": {"value": '<a href="/wiki/User:Jane">Jane Photographer</a>'},
                "AttributionRequired": {"value": attribution_required},
                "Copyrighted": {"value": "False"},
                "Restrictions": {"value": restrictions},
                "ImageDescription": {"value": description},
            },
        }],
    }


class CommonsImageSearchTests(unittest.TestCase):
    def test_photo_search_uses_product_topic_not_generic_pin_headline(self):
        self.assertEqual(
            commons_images.photo_search_query(
                "MIYCOO insulated lunch bag",
                "What to Check Before Buying insulated lunch bag",
            ),
            "MIYCOO insulated lunch bag",
        )

    def test_photo_search_falls_back_to_title_only_when_topic_is_missing(self):
        self.assertEqual(
            commons_images.photo_search_query("", "Dog bed buying checklist"),
            "Dog bed buying checklist",
        )

    def test_search_accepts_relevant_cc0_and_public_domain_photos_only(self):
        payload = {"query": {"pages": [
            file_page("File:Dog on a bed.jpg", "CC0", "A dog sleeping on a bed"),
            file_page("File:Dog on a bed attribution.jpg", "CC BY 4.0", "A dog sleeping on a bed"),
            file_page("File:Dog bed restricted.jpg", "CC0", "A dog sleeping on a bed", restrictions="personality"),
            file_page("File:Mountain landscape.jpg", "CC0", "A mountain landscape"),
        ]}}
        commons_images._CACHE.clear()
        with patch.object(commons_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode("utf-8"))):
            results = commons_images._search("dog beds")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["license"], "CC0")
        self.assertEqual(results[0]["creator"], "Jane Photographer")
        self.assertIn("commons.wikimedia.org", results[0]["source_url"])

    def test_search_results_are_cached_per_topic(self):
        commons_images._CACHE.clear()
        payload = {"query": {"pages": []}}
        with patch.object(commons_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode("utf-8"))) as request:
            commons_images._search("insulated lunch bag")
            commons_images._search("insulated lunch bag")
        request.assert_called_once()


if __name__ == "__main__":
    unittest.main()
