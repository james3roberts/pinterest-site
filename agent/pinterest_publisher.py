"""Official Pinterest API v5 board matching and image-Pin publishing.

Writes are never automatically retried. A lost response after a POST is
reported as outcome-unknown so the operator can reconcile in Pinterest first.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable
from urllib.parse import urlparse

from board_strategy import normalize_board_name

PINTEREST_API = "https://api.pinterest.com/v5"
PINTEREST_CREATE_PIN_URL = f"{PINTEREST_API}/pins"
PINTEREST_BOARDS_URL = f"{PINTEREST_API}/boards"


class PinterestPublishError(RuntimeError):
    """A bounded, credential-safe Pinterest publishing error."""

    def __init__(self, message: str, *, outcome_unknown: bool = False):
        super().__init__(message)
        self.outcome_unknown = outcome_unknown


def _https_url(value: str) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password


def _api_json(
    *,
    method: str,
    url: str,
    access_token: str,
    payload: dict | None = None,
    opener: Callable = urllib.request.urlopen,
) -> dict:
    if not access_token or not access_token.strip():
        raise PinterestPublishError("PINTEREST_ACCESS_TOKEN is not configured.")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {access_token.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method=method,
    )
    try:
        with opener(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        # A 5xx after a write can occur after Pinterest committed the action.
        unknown = method != "GET" and exc.code >= 500
        raise PinterestPublishError(
            f"Pinterest {method} request returned HTTP {exc.code}: {detail}",
            outcome_unknown=unknown,
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PinterestPublishError(
            f"Pinterest {method} request outcome may be unknown ({type(exc).__name__}). "
            "Do not retry until checked in Pinterest.",
            outcome_unknown=method != "GET",
        ) from None
    if status not in (200, 201):
        detail = body.decode("utf-8", errors="replace")[:400]
        raise PinterestPublishError(
            f"Pinterest {method} request returned HTTP {status}: {detail}",
            outcome_unknown=method != "GET" and status >= 500,
        )
    try:
        result = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PinterestPublishError(
            f"Pinterest {method} response was unreadable; reconcile in Pinterest before retrying.",
            outcome_unknown=method != "GET",
        ) from None
    if not isinstance(result, dict):
        raise PinterestPublishError("Pinterest returned an unexpected response object.")
    return result


def list_boards(
    *, access_token: str, opener: Callable = urllib.request.urlopen, max_pages: int = 8
) -> list[dict]:
    """Read every board page (up to Pinterest's 2,000-board account limit)."""
    boards: list[dict] = []
    bookmark = None
    for _ in range(max(1, min(8, max_pages))):
        params = {"page_size": "250"}
        if bookmark:
            params["bookmark"] = bookmark
        result = _api_json(
            method="GET",
            url=f"{PINTEREST_BOARDS_URL}?{urllib.parse.urlencode(params)}",
            access_token=access_token,
            opener=opener,
        )
        items = result.get("items")
        if not isinstance(items, list):
            raise PinterestPublishError("Pinterest board list did not contain an items array.")
        boards.extend(item for item in items if isinstance(item, dict))
        bookmark = result.get("bookmark")
        if not bookmark:
            return boards
    if bookmark:
        raise PinterestPublishError(
            "Pinterest returned more board pages than the safe lookup limit. No new board was created."
        )
    return boards


def find_or_create_board(
    *,
    access_token: str,
    board_name: str,
    description: str = "",
    opener: Callable = urllib.request.urlopen,
) -> dict:
    """Reuse a matching public board, creating it only when none exists."""
    name = " ".join(str(board_name or "").split()).strip()
    if not name or len(name) > 50:
        raise PinterestPublishError("A Pinterest board name of 1–50 characters is required.")
    target = normalize_board_name(name)
    boards = list_boards(access_token=access_token, opener=opener)
    matches = [
        board for board in boards
        if normalize_board_name(board.get("name", "")) == target and board.get("id")
    ]
    if matches:
        # Prefer the user's public board; don't silently route to a secret board.
        public = [board for board in matches if board.get("privacy", "PUBLIC") == "PUBLIC"]
        selected = public[0] if public else matches[0]
        if selected.get("privacy", "PUBLIC") != "PUBLIC":
            raise PinterestPublishError(
                f"The matching board '{name}' exists but is not public. No Pin was published."
            )
        return selected

    created = _api_json(
        method="POST",
        url=PINTEREST_BOARDS_URL,
        access_token=access_token,
        payload={
            "name": name,
            "description": (description or f"JRC shopping guides about {name}.")[:500],
            "privacy": "PUBLIC",
            "is_ads_only": False,
        },
        opener=opener,
    )
    if not created.get("id"):
        raise PinterestPublishError(
            "Pinterest board creation returned no board ID; check Pinterest before retrying.",
            outcome_unknown=True,
        )
    return created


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
    if not board_id or not str(board_id).strip():
        raise PinterestPublishError("A verified Pinterest board ID is required.")
    if not clean_title or len(clean_title) > 100:
        raise PinterestPublishError("Pin title must contain 1–100 characters.")
    if len(clean_description) > 800:
        raise PinterestPublishError("Pin description must be 800 characters or fewer.")
    if not _https_url(image_url):
        raise PinterestPublishError("Pin image must be an absolute HTTPS URL.")
    if not _https_url(link):
        raise PinterestPublishError("Pin destination must be an absolute HTTPS URL.")
    result = _api_json(
        method="POST",
        url=PINTEREST_CREATE_PIN_URL,
        access_token=access_token,
        payload={
            "board_id": str(board_id).strip(),
            "title": clean_title,
            "description": clean_description,
            "link": link.strip(),
            "media_source": {
                "source_type": "image_url",
                "url": image_url.strip(),
                "is_standard": True,
            },
        },
        opener=opener,
    )
    if not result.get("id"):
        raise PinterestPublishError(
            "Pinterest response did not include a Pin ID; check Pinterest before retrying.",
            outcome_unknown=True,
        )
    return result


def publish_image_pin(
    *,
    access_token: str,
    board_name: str,
    title: str,
    description: str,
    image_url: str,
    link: str,
    opener: Callable = urllib.request.urlopen,
) -> tuple[dict, dict]:
    """Find/create the correct public board, then publish one image Pin."""
    board = find_or_create_board(
        access_token=access_token,
        board_name=board_name,
        opener=opener,
    )
    pin = create_image_pin(
        access_token=access_token,
        board_id=str(board["id"]),
        title=title,
        description=description,
        image_url=image_url,
        link=link,
        opener=opener,
    )
    return board, pin
