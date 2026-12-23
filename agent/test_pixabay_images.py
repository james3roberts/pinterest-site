import os
import unittest
from unittest import mock

import pixabay_images
from content_pipeline import category_checks
from openverse_images import has_verified_photo_provenance


class PixabayTests(unittest.TestCase):
    def test_relevance(self):
        self.assertTrue(pixabay_images.is_relevant("leather wallet", "wallet, leather, accessory"))
        self.assertFalse(pixabay_images.is_relevant("winter gloves for motorcycle", "Red motorcycle on a road"))

    def test_strict_matching(self):
        topic = "winter gloves for motorcycle"
        self.assertTrue(pixabay_images.is_relevant(topic, "gloves, motorcycle, winter"))
        self.assertFalse(pixabay_images.is_relevant(topic, "gloves, dog, winter"))
        self.assertFalse(pixabay_images.is_relevant("leather wallet", "leather, wallet, woman"))

    def test_no_key_means_no_request(self):
        with mock.patch.dict(os.environ, {"PIXABAY_API_KEY": ""}):
            self.assertIsNone(pixabay_images.find_pixabay_photo("gloves"))

    def test_provenance(self):
        tail = "; source https://pixabay.com/photos/1/; image https://pixabay.com/get/1.jpg"
        self.assertTrue(has_verified_photo_provenance("Photo: a by b (Pixabay; https://pixabay.com/service/license-summary/)" + tail))
        self.assertFalse(has_verified_photo_provenance("Photo: a by b (Pixabay; https://example.com/)" + tail))

    def test_motorcycle_gear_is_not_automotive(self):
        self.assertEqual(category_checks("winter gloves for motorcycle")[0], "riding gear size and fit")
        self.assertIn("vehicle make, model, and year fitment", category_checks("car dashcam"))
