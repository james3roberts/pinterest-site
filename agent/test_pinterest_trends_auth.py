import json
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs

from pinterest_trends_auth import (
    PinterestTrendsAuthError,
    REQUIRED_SCOPE,
    TOKEN_URL,
    request_trends_token,
)


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = json.dumps(payload).encode("utf-8")
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class PinterestTrendsAuthTests(unittest.TestCase):
    def test_requests_only_the_read_only_trends_scope(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "pinc-test-token",
            "expires_in": 2592000,
            "scope": "user_accounts:read",
        }))
        result = request_trends_token(
            client_id="app-id",
            client_secret="app-secret",
            opener=opener,
        )
        request = opener.call_args.args[0]
        body = parse_qs(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, TOKEN_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertTrue(request.get_header("Authorization").startswith("Basic "))
        self.assertEqual(body["grant_type"], ["client_credentials"])
        self.assertEqual(body["scope"], [REQUIRED_SCOPE])
        self.assertEqual(result["access_token"], "pinc-test-token")
        self.assertGreater(result["access_token_expires_at"], 0)

    def test_can_request_read_only_pin_analytics_scopes(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "pinc-analytics-token",
            "expires_in": 2592000,
            "scope": "boards:read pins:read",
        }))
        result = request_trends_token(
            client_id="app-id",
            client_secret="app-secret",
            scopes="boards:read pins:read",
            opener=opener,
        )
        body = parse_qs(opener.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(body["scope"], ["boards:read pins:read"])
        self.assertEqual(result["access_token"], "pinc-analytics-token")

    def test_rejects_token_without_trends_scope(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "pinc-token",
            "expires_in": 2592000,
            "scope": "pins:read",
        }))
        with self.assertRaisesRegex(PinterestTrendsAuthError, "user_accounts:read"):
            request_trends_token(
                client_id="app-id",
                client_secret="app-secret",
                opener=opener,
            )

    def test_rejects_missing_app_credentials_before_network(self):
        opener = Mock()
        with self.assertRaisesRegex(PinterestTrendsAuthError, "required"):
            request_trends_token(client_id="", client_secret="secret", opener=opener)
        opener.assert_not_called()

    def test_rejects_invalid_token_lifetime(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "pinc-token",
            "expires_in": 0,
            "scope": "user_accounts:read",
        }))
        with self.assertRaisesRegex(PinterestTrendsAuthError, "lifetime"):
            request_trends_token(
                client_id="app-id",
                client_secret="app-secret",
                opener=opener,
            )


if __name__ == "__main__":
    unittest.main()


    def test_http_error_includes_safe_provider_reason_without_request_secrets(self):
        import io
        import urllib.error

        error_body = json.dumps({
            "error": "invalid_scope",
            "error_description": "The requested scope is not enabled for this app.",
        }).encode("utf-8")
        opener = Mock(side_effect=urllib.error.HTTPError(
            TOKEN_URL, 400, "Bad Request", {}, io.BytesIO(error_body)
        ))
        with self.assertRaisesRegex(
            PinterestTrendsAuthError,
            "invalid_scope.*not enabled for this app",
        ):
            request_trends_token(
                client_id="app-id", client_secret="app-secret",
                scopes="boards:read pins:read", opener=opener,
            )
