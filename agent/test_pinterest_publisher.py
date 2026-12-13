import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from pinterest_publisher import (
    PINTEREST_CREATE_PIN_URL,
    PINTEREST_BOARDS_URL,
    PinterestPublishError,
    create_image_pin,
    exchange_authorization_code,
    find_or_create_board,
    list_boards,
    publish_image_pin,
    refresh_access_token,
    PINTEREST_TOKEN_URL,
    pinterest_endpoint,
    pinterest_api_base_url,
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


class PinterestPublisherTests(unittest.TestCase):
    def valid_pin_args(self):
        return {
            "access_token": "test-secret-token",
            "board_id": "board-123",
            "title": "A practical buying guide",
            "description": "Compare the features that matter.",
            "image_url": "https://cdn.example/pin.png",
            "link": "https://jrc.example/guides/example",
        }



    def test_authorization_code_exchange_requires_and_stores_scoped_tokens(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": 2592000,
            "scope": "user_accounts:read boards:read boards:write pins:read pins:write",
        }))
        result = exchange_authorization_code(
            client_id="app-id",
            client_secret="app-secret",
            code="one-time-code",
            redirect_uri="http://localhost:8765/callback",
            opener=opener,
        )
        self.assertEqual(result["access_token"], "access-token")
        self.assertEqual(result["refresh_token"], "refresh-token")
        self.assertGreater(result["access_token_expires_at"], 0)
        request = opener.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertTrue(request.get_header("Authorization").startswith("Basic "))
        body = parse_qs(request.data.decode("utf-8"))
        self.assertEqual(body["grant_type"], ["authorization_code"])
        self.assertEqual(body["code"], ["one-time-code"])
        self.assertEqual(body["redirect_uri"], ["http://localhost:8765/callback"])

    def test_refresh_token_uses_basic_auth_and_requests_required_scopes(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "expires_in": 2592000,
            "scope": "user_accounts:read boards:read boards:write pins:read pins:write",
        }))
        result = refresh_access_token(
            client_id="app-id",
            client_secret="app-secret",
            refresh_token="old-refresh-token",
            opener=opener,
        )
        self.assertEqual(result["access_token"], "new-access-token")
        self.assertGreater(result["access_token_expires_at"], 0)
        request = opener.call_args.args[0]
        self.assertEqual(request.full_url, pinterest_endpoint("oauth/token"))
        self.assertEqual(request.get_method(), "POST")
        self.assertTrue(request.get_header("Authorization").startswith("Basic "))
        body = parse_qs(request.data.decode("utf-8"))
        self.assertEqual(body["grant_type"], ["refresh_token"])
        self.assertEqual(body["refresh_token"], ["old-refresh-token"])
        self.assertIn("pins:write", body["scope"][0])
        self.assertIn("user_accounts:read", body["scope"][0])

    def test_refresh_token_rejects_missing_required_scopes(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "token",
            "scope": "boards:read pins:read",
        }))
        with self.assertRaisesRegex(PinterestPublishError, "missing"):
            refresh_access_token(
                client_id="app-id",
                client_secret="app-secret",
                refresh_token="refresh",
                opener=opener,
            )
        opener.assert_called_once()



    def test_sandbox_refresh_token_uses_sandbox_oauth_endpoint(self):
        opener = Mock(return_value=FakeResponse({
            "access_token": "sandbox-access",
            "refresh_token": "sandbox-refresh",
            "expires_in": 2592000,
            "scope": "user_accounts:read boards:read boards:write pins:read pins:write",
        }))
        with patch.dict("os.environ", {"PINTEREST_ENVIRONMENT": "sandbox"}, clear=False):
            refresh_access_token(
                client_id="app-id",
                client_secret="app-secret",
                refresh_token="sandbox-refresh-old",
                opener=opener,
            )
        self.assertEqual(
            opener.call_args.args[0].full_url,
            "https://api-sandbox.pinterest.com/v5/oauth/token",
        )

    def test_sandbox_environment_uses_only_official_sandbox_api_host(self):
        with patch.dict("os.environ", {"PINTEREST_ENVIRONMENT": "sandbox"}, clear=False):
            self.assertEqual(pinterest_api_base_url(), "https://api-sandbox.pinterest.com/v5")
            self.assertEqual(pinterest_endpoint("pins"), "https://api-sandbox.pinterest.com/v5/pins")
            self.assertEqual(pinterest_endpoint("oauth/token"), "https://api-sandbox.pinterest.com/v5/oauth/token")

    def test_unknown_environment_is_rejected(self):
        with patch.dict("os.environ", {"PINTEREST_ENVIRONMENT": "https://evil.example"}, clear=False):
            with self.assertRaisesRegex(PinterestPublishError, "must be"):
                pinterest_api_base_url()

    def test_posts_one_image_pin_to_official_v5_endpoint(self):
        opener = Mock(return_value=FakeResponse({"id": "pin-456"}, 201))
        result = create_image_pin(**self.valid_pin_args(), opener=opener)
        self.assertEqual(result["id"], "pin-456")
        opener.assert_called_once()
        request = opener.call_args.args[0]
        self.assertEqual(request.full_url, PINTEREST_CREATE_PIN_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret-token")
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["board_id"], "board-123")
        self.assertEqual(body["media_source"]["source_type"], "image_url")
        self.assertEqual(body["media_source"]["url"], "https://cdn.example/pin.png")
        self.assertEqual(body["link"], "https://jrc.example/guides/example")

    def test_existing_board_is_reused_case_and_punctuation_insensitively(self):
        opener = Mock(return_value=FakeResponse({
            "items": [{"id": "board-existing", "name": "Gift Ideas for Women", "privacy": "PUBLIC"}],
            "bookmark": None,
        }))
        board = find_or_create_board(
            access_token="token",
            board_name=" gift ideas FOR women! ",
            opener=opener,
        )
        self.assertEqual(board["id"], "board-existing")
        opener.assert_called_once()
        self.assertEqual(opener.call_args.args[0].get_method(), "GET")

    def test_missing_board_is_created_publicly_before_pin_is_created(self):
        opener = Mock(side_effect=[
            FakeResponse({"items": [], "bookmark": None}),
            FakeResponse({"id": "board-new", "name": "Work Gear & Tools", "privacy": "PUBLIC"}, 201),
            FakeResponse({"id": "pin-new"}, 201),
        ])
        board, pin = publish_image_pin(
            access_token="token",
            board_name="Work Gear & Tools",
            title="Work gloves buying checklist",
            description="Compare fit and materials.",
            image_url="https://cdn.example/work.png",
            link="https://jrc.example/guides/work-gloves",
            opener=opener,
        )
        self.assertEqual(board["id"], "board-new")
        self.assertEqual(pin["id"], "pin-new")
        self.assertEqual(opener.call_count, 3)
        create_board_request = opener.call_args_list[1].args[0]
        self.assertEqual(create_board_request.full_url, PINTEREST_BOARDS_URL)
        self.assertEqual(create_board_request.get_method(), "POST")
        board_body = json.loads(create_board_request.data.decode("utf-8"))
        self.assertEqual(board_body["name"], "Work Gear & Tools")
        self.assertEqual(board_body["privacy"], "PUBLIC")
        pin_request = opener.call_args_list[2].args[0]
        self.assertEqual(json.loads(pin_request.data.decode("utf-8"))["board_id"], "board-new")

    def test_board_listing_follows_pagination(self):
        opener = Mock(side_effect=[
            FakeResponse({"items": [{"id": "a", "name": "A"}], "bookmark": "next"}),
            FakeResponse({"items": [{"id": "b", "name": "B"}], "bookmark": None}),
        ])
        boards = list_boards(access_token="token", opener=opener)
        self.assertEqual([b["id"] for b in boards], ["a", "b"])
        self.assertEqual(parse_qs(urlparse(opener.call_args_list[1].args[0].full_url).query)["bookmark"], ["next"])

    def test_no_duplicate_board_created_when_board_list_is_incomplete(self):
        opener = Mock(return_value=FakeResponse({"items": [], "bookmark": "more"}))
        with self.assertRaisesRegex(PinterestPublishError, "safe lookup limit"):
            find_or_create_board(access_token="token", board_name="New Board", opener=opener, )
        self.assertEqual(opener.call_count, 64)
        self.assertTrue(all(call.args[0].get_method() == "GET" for call in opener.call_args_list))

    def test_private_matching_board_causes_a_public_board_to_be_created(self):
        opener = Mock(side_effect=[
            FakeResponse({"items": [{"id": "private-1", "name": "Gift Ideas", "privacy": "SECRET"}], "bookmark": None}),
            FakeResponse({"id": "public-2", "name": "Gift Ideas", "privacy": "PUBLIC"}, 201),
        ])
        board = find_or_create_board(access_token="token", board_name="Gift Ideas", opener=opener)
        self.assertEqual(board["id"], "public-2")
        self.assertEqual(opener.call_count, 2)
        self.assertEqual(opener.call_args_list[1].args[0].get_method(), "POST")

    def test_common_existing_board_alias_is_reused(self):
        opener = Mock(return_value=FakeResponse({
            "items": [{"id": "board-alias", "name": "Gifts for Her", "privacy": "PUBLIC"}],
            "bookmark": None,
        }))
        board = find_or_create_board(access_token="token", board_name="Gift Ideas for Women", opener=opener)
        self.assertEqual(board["id"], "board-alias")
        opener.assert_called_once()

    def test_missing_credentials_and_invalid_urls_are_blocked_before_network(self):
        for patch in (
            {"access_token": ""},
            {"board_id": ""},
            {"image_url": "http://cdn.example/pin.png"},
            {"link": "javascript:alert(1)"},
        ):
            opener = Mock()
            with self.subTest(patch=patch), self.assertRaises(PinterestPublishError):
                create_image_pin(**{**self.valid_pin_args(), **patch}, opener=opener)
            opener.assert_not_called()

    def test_informational_pin_can_be_created_without_a_destination_link(self):
        opener = Mock(return_value=FakeResponse({"id": "info-pin-1"}, 201))
        args = self.valid_pin_args()
        args.pop("link")
        result = create_image_pin(**args, opener=opener)
        self.assertEqual(result["id"], "info-pin-1")
        body = json.loads(opener.call_args.args[0].data.decode("utf-8"))
        self.assertNotIn("link", body)

    def test_optional_destination_is_validated_when_present(self):
        opener = Mock()
        args = self.valid_pin_args()
        args["link"] = "javascript:alert(1)"
        with self.assertRaisesRegex(PinterestPublishError, "when supplied"):
            create_image_pin(**args, opener=opener)
        opener.assert_not_called()

    def test_timeout_after_write_is_never_retried_and_marked_unknown(self):
        opener = Mock(side_effect=TimeoutError("network timeout"))
        with self.assertRaises(PinterestPublishError) as caught:
            create_image_pin(**self.valid_pin_args(), opener=opener)
        self.assertTrue(caught.exception.outcome_unknown)
        opener.assert_called_once()

    def test_response_without_remote_pin_id_is_not_reported_as_success(self):
        opener = Mock(return_value=FakeResponse({"status": "created"}, 201))
        with self.assertRaises(PinterestPublishError) as caught:
            create_image_pin(**self.valid_pin_args(), opener=opener)
        self.assertTrue(caught.exception.outcome_unknown)
        opener.assert_called_once()


if __name__ == "__main__":
    unittest.main()
