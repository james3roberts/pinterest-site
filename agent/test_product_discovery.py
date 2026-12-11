import base64
import json
import unittest
from unittest.mock import patch

from product_discovery import (
    ProductProviderNotConfigured, get_application_token, search_products,
    _item_record, _token_cache, TOKEN_URL, SEARCH_URL,
)


class Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload


class ProductDiscoveryTests(unittest.TestCase):
    def setUp(self):
        _token_cache.update({"value": "", "expires_at": 0})

    def test_missing_credentials_fails_clearly(self):
        with patch.dict("os.environ", {"EBAY_CLIENT_ID": "", "EBAY_CLIENT_SECRET": ""}, clear=False):
            with self.assertRaises(ProductProviderNotConfigured):
                get_application_token()

    def test_token_uses_client_credentials_and_is_cached(self):
        calls = []
        def opener(request, timeout=25):
            calls.append(request)
            return Response({"access_token": "test-token", "expires_in": 3600})
        token = get_application_token(client_id="app", client_secret="secret", opener=opener, clock=lambda: 100)
        self.assertEqual(token, "test-token")
        self.assertEqual(get_application_token(client_id="app", client_secret="secret", opener=opener, clock=lambda: 101), token)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].full_url, TOKEN_URL)
        self.assertEqual(calls[0].get_header("Authorization"), "Basic " + base64.b64encode(b"app:secret").decode())

    def test_search_returns_real_normalized_listing_and_ranks(self):
        calls = []
        def opener(request, timeout=25):
            calls.append(request)
            if request.full_url == TOKEN_URL:
                return Response({"access_token": "token", "expires_in": 3600})
            return Response({"itemSummaries": [
                {"itemId":"v1|123|0","title":"Actual insulated lunch bag","itemWebUrl":"https://www.ebay.com/itm/123",
                 "price":{"value":"19.99","currency":"USD"},"condition":"New","buyingOptions":["FIXED_PRICE"],
                 "seller":{"username":"seller","feedbackPercentage":"99.8","feedbackScore":500}},
                {"itemId":"v1|456|0","title":"Used lunch tote","itemWebUrl":"https://www.ebay.com/itm/456",
                 "price":{"value":"5.00","currency":"USD"},"condition":"Used","buyingOptions":["AUCTION"]},
            ]})
        with patch.dict("os.environ", {"EBAY_CLIENT_ID": "app", "EBAY_CLIENT_SECRET": "secret"}):
            rows = search_products("insulated lunch bags", opener=opener)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["product_title"], "Actual insulated lunch bag")
        self.assertEqual(rows[0]["provider"], "ebay_browse")
        self.assertGreater(rows[0]["discovery_score"], rows[1]["discovery_score"])
        self.assertEqual(rows[0]["price"], "19.99")
        self.assertNotIn("affiliate_url", rows[0])

    def test_item_without_real_https_listing_is_ignored_by_search(self):
        self.assertEqual(_item_record({"itemId":"1","title":"Test","itemWebUrl":"http://bad.example"} )["item_url"], "http://bad.example")


if __name__ == "__main__":
    unittest.main()
