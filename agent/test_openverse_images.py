import json
import unittest
from unittest.mock import patch

import openverse_images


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
    def test_search_keeps_only_relevant_cc0_or_public_domain_photographs(self):
        payload = {
            "results": [
                {
                    "title": "Dog sleeping on a bed",
                    "url": "https://images.example/dog-bed.jpg",
                    "license": "cc0",
                    "width": 1600,
                    "height": 1000,
                    "tags": [{"name": "dog"}, {"name": "bed"}],
                },
                {
                    "title": "Dog sleeping on a bed",
                    "url": "https://images.example/attribution.jpg",
                    "license": "by",
                    "width": 1600,
                    "height": 1000,
                    "tags": [{"name": "dog"}, {"name": "bed"}],
                },
                {
                    "title": "Mountain landscape",
                    "url": "https://images.example/mountain.jpg",
                    "license": "cc0",
                    "width": 1600,
                    "height": 1000,
                    "tags": [{"name": "mountain"}],
                },
            ]
        }
        openverse_images._CACHE.clear()
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode("utf-8"))):
            results = openverse_images._search("dog beds")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["url"], "https://images.example/dog-bed.jpg")

    def test_search_results_are_cached_per_topic(self):
        openverse_images._CACHE.clear()
        payload = {"results": []}
        with patch.object(openverse_images.urllib.request, "urlopen",
                          return_value=FakeResponse(json.dumps(payload).encode("utf-8"))) as request:
            openverse_images._search("insulated lunch bag")
            openverse_images._search("insulated lunch bag")
        request.assert_called_once()


if __name__ == "__main__":
    unittest.main()
