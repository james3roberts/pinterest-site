import unittest
from unittest.mock import MagicMock, patch

import preflight


class StoragePreflightTests(unittest.TestCase):
    def test_storage_bucket_check_uses_read_only_get(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "sb_secret_test"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/storage/v1/bucket/jrc-pins", request.full_url)
        self.assertEqual(request.get_header("Apikey"), "sb_secret_test")
        self.assertIsNone(request.get_header("Authorization"))

    def test_legacy_key_uses_authorization_header(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        with patch.object(preflight.urllib.request, "urlopen", return_value=response) as open_url:
            self.assertTrue(preflight.storage_bucket_exists("https://example.supabase.co", "legacy-jwt"))
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer legacy-jwt")


if __name__ == "__main__":
    unittest.main()
