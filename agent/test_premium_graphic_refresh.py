import unittest
from unittest.mock import patch

import worker


class PremiumGraphicRefreshTests(unittest.TestCase):
    def test_refreshes_old_candidate_and_opportunity_drafts_only(self):
        pins = [
            {"id": "pin-old", "product_candidate_id": "candidate-old",
             "opportunity_id": None, "title": "Gifts for men", "creative_angle": "Quick reference",
             "image_url": "https://storage.test/old.png"},
            {"id": "pin-current", "product_candidate_id": "candidate-current",
             "opportunity_id": None, "title": "Gifts for women", "creative_angle": "Quick reference",
             "image_url": "https://storage.test/current.png"},
            {"id": "pin-topic", "product_candidate_id": None,
             "opportunity_id": "opportunity-topic", "title": "Dog beds", "creative_angle": "Checklist",
             "image_url": "https://storage.test/topic.png"},
            {"id": "pin-unverified-photo", "product_candidate_id": "candidate-photo",
             "opportunity_id": None, "title": "Dog beds", "creative_angle": "Photo",
             "image_url": "https://storage.test/unverified-photo.png"},
            {"id": "pin-verified-photo", "product_candidate_id": "candidate-verified",
             "opportunity_id": None, "title": "Dog beds", "creative_angle": "Photo",
             "image_url": "https://storage.test/verified-photo.png"},
        ]
        assets = [
            {"id": "asset-old", "public_url": "https://storage.test/old.png",
             "alt_text": "JRC Gear Guide Pin graphic: old"},
            {"id": "asset-current", "public_url": "https://storage.test/current.png",
             "alt_text": "JRC Finds original Pin artwork v3: current"},
            {"id": "asset-topic", "public_url": "https://storage.test/topic.png",
             "alt_text": "JRC Gear Guide Pin graphic: topic"},
            {"id": "asset-unverified-photo", "public_url": "https://storage.test/unverified-photo.png",
             "alt_text": "Photo: missing license and source metadata"},
            {"id": "asset-verified-photo", "public_url": "https://storage.test/verified-photo.png",
             "alt_text": "Photo: Dog Bed by Photographer (CC0; https://creativecommons.org/publicdomain/zero/1.0/); source https://example.test/photo; image https://cdn.example.test/photo.jpg"},
        ]
        patched = []
        uploaded = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return pins
            if table == "media_assets" and method == "GET":
                return assets
            if table == "pinterest_pins" and method == "PATCH":
                patched.append((query, payload))
                return [{"id": "updated"}]
            return []

        def fake_upload(owner_id, pin, variant, **kwargs):
            uploaded.append((owner_id, pin["id"], variant, kwargs))
            return f"https://storage.test/{pin['id']}-v2.png"

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset", side_effect=fake_upload):
            result = worker.ensure_premium_pin_graphics()

        self.assertEqual(result["pins_checked"], 5)
        self.assertEqual(result["graphics_refreshed"], 3)
        self.assertEqual([row[0] for row in uploaded], ["candidate-old", "opportunity-topic", "candidate-photo"])
        self.assertTrue(all(row[3].get("allow_photo") is True for row in uploaded))
        self.assertTrue(all(row[3].get("require_photo") is False for row in uploaded))
        self.assertEqual([query.split("&")[0] for query, _ in patched],
                         ["id=eq.pin-old", "id=eq.pin-topic", "id=eq.pin-unverified-photo"])

    def test_current_graphics_are_not_regenerated(self):
        pins = [{
            "id": "pin-current", "product_candidate_id": "candidate-1",
            "opportunity_id": None, "title": "Dog beds", "creative_angle": "Checklist",
            "image_url": "https://storage.test/current.png",
        }]

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "GET":
                return pins
            if table == "media_assets" and method == "GET":
                return [{"id": "asset-1", "public_url": "https://storage.test/current.png",
                         "alt_text": "JRC Finds original Pin artwork v3: current"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upload_pin_asset") as upload:
            result = worker.ensure_premium_pin_graphics()

        self.assertEqual(result["graphics_refreshed"], 0)
        upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
