import json
import unittest
from unittest.mock import Mock

from pinterest_publisher import (
    PINTEREST_CREATE_PIN_URL,
    PinterestPublishError,
    create_image_pin,
)


class FakeResponse:
    status = 201

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class PinterestPublisherTests(unittest.TestCase):
    def valid_args(self):
        return {
            "access_token": "test-secret-token",
            "board_id": "board-123",
            "title": "A practical buying guide",
            "description": "Compare the features that matter.",
            "image_url": "https://cdn.example/pin.png",
            "link": "https://jrc.example/guides/example",
        }

    def test_posts_one_image_pin_to_official_v5_endpoint(self):
        opener = Mock(return_value=FakeResponse({"id": "pin-456", "created_at": "2026-12-06T00:00:00Z"}))
        result = create_image_pin(**self.valid_args(), opener=opener)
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

    def test_missing_credentials_and_invalid_urls_are_blocked_before_network(self):
        for patch in (
            {"access_token": ""},
            {"board_id": ""},
            {"image_url": "http://cdn.example/pin.png"},
            {"link": "javascript:alert(1)"},
        ):
            opener = Mock()
            with self.subTest(patch=patch), self.assertRaises(PinterestPublishError):
                create_image_pin(**{**self.valid_args(), **patch}, opener=opener)
            opener.assert_not_called()

    def test_timeout_or_lost_response_is_never_retried(self):
        opener = Mock(side_effect=TimeoutError("network timeout"))
        with self.assertRaisesRegex(PinterestPublishError, "Do not retry"):
            create_image_pin(**self.valid_args(), opener=opener)
        opener.assert_called_once()

    def test_response_without_remote_pin_id_is_not_reported_as_success(self):
        opener = Mock(return_value=FakeResponse({"status": "created"}))
        with self.assertRaisesRegex(PinterestPublishError, "did not include a Pin ID"):
            create_image_pin(**self.valid_args(), opener=opener)
        opener.assert_called_once()


if __name__ == "__main__":
    unittest.main()
