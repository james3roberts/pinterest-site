"""Official Pinterest API v5 image-Pin publishing adapter.

This module deliberately performs one POST and never retries it. It is not
wired into the worker until JRC has approved Pinterest API access, a token,
and a destination board configured.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlparse


PINTEREST_CREATE_PIN_URL = "https://api.pinterest.com/v5/pins"


class PinterestPublishError(RuntimeError):
    """A bounded, credential-safe Pinterest publishing error."""


def _https_url(value: str) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password


def create_image_pin(
    *,
    access_token: str,
    board_id: str,
    title: str,
    description: str,
    image_url: str,
    link: str,
    opener: Callable = urllib.request.urlopen,
) -> dict:
    """Create one original image Pin. Never retry this POST automatically."""
    clean_title = title.strip() if isinstance(title, str) else ""
    clean_description = description.strip() if isinstance(description, str) else ""
    if not access_token or not access_token.strip():
        raise PinterestPublishError("PINTEREST_ACCESS_TOKEN is not configured.")
    if not board_id or not board_id.strip():
        raise PinterestPublishError("PINTEREST_BOARD_ID is not configured.")
    if not clean_title or len(clean_title) > 100:
        raise PinterestPublishError("Pin title must contain 1–100 characters.")
    if len(clean_description) > 800:
        raise PinterestPublishError("Pin description must be 800 characters or fewer.")
    if not _https_url(image_url):
        raise PinterestPublishError("Pin image must be an absolute HTTPS URL.")
    if not _https_url(link):
        raise PinterestPublishError("Pin destination must be an absolute HTTPS URL.")

    payload = {
        "board_id": board_id.strip(),
        "title": clean_title,
        "description": clean_description,
        "link": link.strip(),
        "media_source": {
            "source_type": "image_url",
            "url": image_url.strip(),
            "is_standard": True,
        },
    }
    request = urllib.request.Request(
        PINTEREST_CREATE_PIN_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    # A timeout or lost response can leave the remote outcome ambiguous.
    # Never replay this write; reconcile manually before any new attempt.
    try:
        with opener(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise PinterestPublishError(f"Pinterest rejected the Pin (HTTP {exc.code}): {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PinterestPublishError(
            f"Pinterest request outcome may be unknown ({type(exc).__name__}). Do not retry until checked in Pinterest."
        ) from None

    if status not in (200, 201):
        detail = body.decode("utf-8", errors="replace")[:500]
        raise PinterestPublishError(f"Pinterest returned HTTP {status}: {detail}")
    try:
        result = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PinterestPublishError("Pinterest returned an unreadable success response; check Pinterest before retrying.") from None
    if not isinstance(result, dict) or not result.get("id"):
        raise PinterestPublishError("Pinterest response did not include a Pin ID; check Pinterest before retrying.")
    return result
