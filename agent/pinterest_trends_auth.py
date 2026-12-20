"""Pinterest Trends-only Client Credentials authentication."""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

TOKEN_URL = "https://api.pinterest.com/v5/oauth/token"
REQUIRED_SCOPE = "user_accounts:read"


class PinterestTrendsAuthError(RuntimeError):
    """Safe-to-display error from the Pinterest token endpoint."""


def _safe_pinterest_error_detail(raw: bytes) -> str:
    """Extract only provider error identifiers/messages; never echo request data."""
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    if not isinstance(payload, dict):
        return ""
    code = payload.get("error")
    description = payload.get("error_description") or payload.get("message")
    detail = f"{code}: {description}" if code and description else description or code
    return " ".join(str(detail or "").split())[:300]


def request_trends_token(
    *,
    client_id: str,
    client_secret: str,
    scopes: str = REQUIRED_SCOPE,
    opener: Callable = urllib.request.urlopen,
) -> dict:
    """Create a read-only app token with the requested least-privilege scopes."""
    if not client_id.strip() or not client_secret.strip():
        raise PinterestTrendsAuthError("Pinterest app ID and app secret are required.")

    credentials = base64.b64encode(
        f"{client_id}:{client_secret}".encode("utf-8")
    ).decode("ascii")
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "scope": scopes,
    }).encode("utf-8")
    request = urllib.request.Request(
        TOKEN_URL,
        data=body,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with opener(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = _safe_pinterest_error_detail(exc.read(4096))
        suffix = f": {detail}" if detail else ""
        raise PinterestTrendsAuthError(
            f"Pinterest token request failed (HTTP {exc.code}){suffix}. Check the app credentials, requested scopes, and app access tier."
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PinterestTrendsAuthError(
            f"Pinterest Trends token request could not be completed ({type(exc).__name__})."
        ) from None

    if status != 200:
        raise PinterestTrendsAuthError(
            f"Pinterest Trends token request returned HTTP {status}."
        )
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PinterestTrendsAuthError("Pinterest returned an unreadable token response.") from None

    if not isinstance(result, dict) or not result.get("access_token"):
        raise PinterestTrendsAuthError("Pinterest did not return an access token.")

    granted_scopes = set(str(result.get("scope") or "").replace(",", " ").split())
    required_scopes = set(str(scopes).replace(",", " ").split())
    if not required_scopes.issubset(granted_scopes):
        missing = ", ".join(sorted(required_scopes - granted_scopes))
        raise PinterestTrendsAuthError(
            "Pinterest did not grant the requested scope(s): " + missing
        )
    try:
        expires_in = int(result.get("expires_in") or 0)
    except (TypeError, ValueError):
        expires_in = 0
    if expires_in <= 0:
        raise PinterestTrendsAuthError("Pinterest returned an invalid token lifetime.")

    result["access_token_expires_at"] = int(time.time()) + expires_in
    return result
