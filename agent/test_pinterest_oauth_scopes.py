import json
import unittest
from urllib.parse import parse_qs

from pinterest_publisher import (
    PinterestPublishError,
    exchange_authorization_code,
    refresh_access_token,
)


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class PinterestOAuthScopeTests(unittest.TestCase):
    ALL_SCOPES = "user_accounts:read boards:read boards:write pins:read pins:write"

    def test_authorization_exchange_requires_trends_and_publishing_scopes(self):
        response = {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_in": 3600,
            "scope": self.ALL_SCOPES,
        }
        result = exchange_authorization_code(
            client_id="app-id",
            client_secret="app-secret",
            code="one-time-code",
            redirect_uri="http://localhost:8765/callback",
            opener=lambda *_args, **_kwargs: FakeResponse(response),
        )
        self.assertEqual(result["access_token"], "access")
        self.assertIn("access_token_expires_at", result)

    def test_authorization_exchange_rejects_token_missing_trends_scope(self):
        response = {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_in": 3600,
            "scope": "boards:read boards:write pins:read pins:write",
        }
        with self.assertRaisesRegex(PinterestPublishError, "required Trends, board, and Pin scopes"):
            exchange_authorization_code(
                client_id="app-id",
                client_secret="app-secret",
                code="one-time-code",
                redirect_uri="http://localhost:8765/callback",
                opener=lambda *_args, **_kwargs: FakeResponse(response),
            )

    def test_refresh_preserves_trends_scope_and_allows_future_scans(self):
        response = {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "expires_in": 3600,
            "scope": self.ALL_SCOPES,
        }
        captured = {}

        def opener(request, **_kwargs):
            captured["body"] = parse_qs(request.data.decode("utf-8"))
            return FakeResponse(response)

        refresh_access_token(
            client_id="app-id",
            client_secret="app-secret",
            refresh_token="old-refresh",
            opener=opener,
        )
        self.assertEqual(
            captured["body"]["scope"],
            [self.ALL_SCOPES],
        )

    def test_refresh_rejects_token_missing_trends_scope(self):
        response = {
            "access_token": "new-access",
            "expires_in": 3600,
            "scope": "boards:read boards:write pins:read pins:write",
        }
        with self.assertRaisesRegex(PinterestPublishError, "missing one or more required"):
            refresh_access_token(
                client_id="app-id",
                client_secret="app-secret",
                refresh_token="old-refresh",
                opener=lambda *_args, **_kwargs: FakeResponse(response),
            )


if __name__ == "__main__":
    unittest.main()
