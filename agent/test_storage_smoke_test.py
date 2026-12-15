import unittest
from unittest.mock import MagicMock

from storage_smoke_test import storage_round_trip


class StorageSmokeTest(unittest.TestCase):
    def test_upload_read_and_delete_round_trip(self):
        payload = b"JRC Market Hunter temporary storage check.\n"
        calls = []

        def opener(request, timeout=20):
            calls.append(request)
            response = MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = payload if request.get_method() == "GET" else b""
            return response

        path = storage_round_trip("https://example.supabase.co", "sb_secret_test", opener=opener)

        self.assertTrue(path.startswith(".healthcheck/market-hunter-"))
        self.assertEqual([r.get_method() for r in calls], ["POST", "GET", "GET", "DELETE"])
        self.assertIn("/storage/v1/object/jrc-pins/", calls[0].full_url)
        self.assertIn("/storage/v1/object/public/jrc-pins/", calls[1].full_url)
        self.assertIsNone(calls[1].get_header("Apikey"))
        self.assertIsNone(calls[1].get_header("Authorization"))
        self.assertIn("/storage/v1/object/authenticated/jrc-pins/", calls[2].full_url)
        self.assertEqual(calls[0].get_header("Apikey"), "sb_secret_test")
        self.assertIsNone(calls[0].get_header("Authorization"))

    def test_legacy_service_role_key_uses_bearer_header(self):
        payload = b"JRC Market Hunter temporary storage check.\n"

        def opener(request, timeout=20):
            response = MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = payload if request.get_method() == "GET" else b""
            return response

        storage_round_trip("https://example.supabase.co", "legacy-jwt", opener=opener)

    def test_public_read_failure_attempts_cleanup(self):
        calls = []

        def opener(request, timeout=20):
            calls.append(request)
            if "/object/public/" in request.full_url:
                raise RuntimeError("public read failed")
            response = MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = b""
            return response

        with self.assertRaisesRegex(RuntimeError, "public read failed"):
            storage_round_trip("https://example.supabase.co", "sb_secret_test", opener=opener)
        self.assertEqual([r.get_method() for r in calls], ["POST", "GET", "DELETE"])
        self.assertIn("/storage/v1/object/public/jrc-pins/", calls[1].full_url)

    def test_failed_read_attempts_cleanup(self):
        calls = []

        def opener(request, timeout=20):
            calls.append(request.get_method())
            if request.get_method() == "GET":
                raise RuntimeError("read failed")
            response = MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = b""
            return response

        with self.assertRaisesRegex(RuntimeError, "read failed"):
            storage_round_trip("https://example.supabase.co", "sb_secret_test", opener=opener)
        self.assertEqual(calls, ["POST", "GET", "DELETE"])


if __name__ == "__main__":
    unittest.main()
