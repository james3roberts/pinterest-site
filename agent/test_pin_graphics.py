import io
import unittest

from PIL import Image
from unittest.mock import patch


def sample_photo():
    photo = Image.new('RGB', (900, 600), (90, 130, 160))
    output = io.BytesIO()
    photo.save(output, format='JPEG')
    return output.getvalue()

from pin_graphics import render_pin_png


class PremiumPinGraphicsTests(unittest.TestCase):
    def test_missing_photo_uses_original_topic_specific_art(self):
        raw = render_pin_png("Dog beds", "Buying checklist", 0)
        image = Image.open(io.BytesIO(raw))
        self.assertEqual(image.size, (1000, 1500))
        self.assertEqual(image.mode, "RGB")
        self.assertGreater(len(raw), 1_000)

    def test_missing_photo_renders_other_commercial_categories(self):
        for topic in ("Gifts for women under $50", "Walking shoes for men",
                      "Winter gloves for construction workers"):
            with self.subTest(topic=topic):
                raw = render_pin_png(topic, "Buying checklist", 1)
                self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_broad_consumer_markets_receive_original_category_artwork(self):
        topics = (
            "Garden tools and planters",
            "Car accessories and dashcams",
            "Baby strollers and travel gear",
            "Office desk accessories",
            "Basketball and fitness equipment",
            "Craft and sewing supplies",
            "Cleaning tools and laundry",
            "Guitar and music accessories",
            "Camping tents and hiking gear",
            "Beauty and skincare products",
        )
        for topic in topics:
            with self.subTest(topic=topic):
                raw = render_pin_png(topic, "Quick reference", 2)
                image = Image.open(io.BytesIO(raw))
                self.assertEqual(image.size, (1000, 1500))
                self.assertGreater(len(raw), 1_000)

    def test_personal_care_and_household_essentials_use_distinct_original_art(self):
        import pin_graphics

        with patch.object(pin_graphics, "_personal_care_art", wraps=pin_graphics._personal_care_art) as personal:
            render_pin_png("Before You Choose Toothpaste", "Quick reference", 0)
            personal.assert_called_once()

        with patch.object(pin_graphics, "_household_essentials_art", wraps=pin_graphics._household_essentials_art) as household:
            render_pin_png("Paper Towels: Details Worth Checking", "Quick reference", 0)
            household.assert_called_once()

    def test_invalid_photo_bytes_fall_back_to_original_art(self):
        raw = render_pin_png("Dog beds", "Buying checklist", 0, b"not an image")
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
    def test_outputs_a_tall_original_pin_image(self):
        raw = render_pin_png(
            "Before You Choose gifts for men under $50: 3 Things to Think About",
            "Quick reference",
            0,
            sample_photo(),
        )
        image = Image.open(io.BytesIO(raw))
        self.assertEqual(image.size, (1000, 1500))
        self.assertEqual(image.mode, "RGB")
        self.assertGreater(len(raw), 1_000)

    def test_variants_use_distinct_visual_palettes(self):
        first = render_pin_png("Gifts for women under $50", "Buying checklist", 0, sample_photo())
        second = render_pin_png("Gifts for women under $50", "Buying checklist", 1, sample_photo())
        self.assertNotEqual(first, second)

    def test_long_titles_still_render_without_clipping_errors(self):
        raw = render_pin_png(
            "What to Check Before Buying the Best Everyday Dog Beds for Large Senior Dogs",
            "Feature comparison",
            2,
            sample_photo(),
        )
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()