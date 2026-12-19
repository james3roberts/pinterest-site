#!/usr/bin/env python3
"""Sanitized Pinterest access audit for JRC Market Hunter.

Run from the repository root:
    .venv/bin/python agent/audit_pinterest_access.py

The audit never prints tokens or secrets and never creates boards or Pins.
It tests read permissions with GET requests. If app credentials are present
without a Trends token, it obtains a short-lived read-only Client Credentials
token in memory; it does not write that token to disk.
"""
from __future__ import annotations

import os
import sys
from typing import Any

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pinterest_publisher import _api_json, pinterest_api_base_url
from pinterest_trends import fetch_trending_keywords, fetch_trending_product_categories
from pinterest_trends_auth import request_trends_token
from worker import load_env


def _scopes(value: str | None) -> set[str]:
    return set(str(value or "").replace(",", " ").split())


def _items_count(value: Any) -> int | None:
    if isinstance(value, dict) and isinstance(value.get("items"), list):
        return len(value["items"])
    if isinstance(value, list):
        return len(value)
    return None


def collect_report() -> dict:
    """Run bounded GET checks and return credential-free results."""
    environment = os.getenv("PINTEREST_ENVIRONMENT", "production").strip().lower()
    tier = os.getenv("PINTEREST_ACCESS_TIER", "trial").strip().lower()
    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip()
    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip()
    access_token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    refresh_token = os.getenv("PINTEREST_REFRESH_TOKEN", "").strip()
    recorded_scopes = _scopes(os.getenv("PINTEREST_GRANTED_SCOPES"))
    report: dict[str, Any] = {
        "environment": environment,
        "configured_access_tier": tier,
        "tier_verified_by_pinterest": False,
        "app_id_present": bool(client_id),
        "app_secret_present": bool(client_secret),
        "publisher_access_token_present": bool(access_token),
        "publisher_refresh_token_present": bool(refresh_token),
        "publisher_auto_refresh_configured": bool(client_id and client_secret and refresh_token),
        "publisher_scope_recorded": sorted(recorded_scopes),
        "publisher_write_scopes_recorded": {
            "boards:write": "boards:write" in recorded_scopes,
            "pins:write": "pins:write" in recorded_scopes,
        },
        "publisher_checks": {},
        "trends_checks": {},
        "warnings": [],
    }

    if environment not in {"production", "sandbox"}:
        report["warnings"].append("PINTEREST_ENVIRONMENT is invalid.")
    if tier not in {"trial", "standard"}:
        report["warnings"].append("PINTEREST_ACCESS_TIER is invalid.")
    else:
        report["warnings"].append(
            "Access tier is a local setting only; confirm Trial/Standard approval in the Pinterest developer portal."
        )

    if access_token:
        base = pinterest_api_base_url()
        for name, path in (
            ("account_read", "/user_account"),
            ("boards_read", "/boards?page_size=1"),
            ("pins_read", "/pins?page_size=1"),
        ):
            try:
                result = _api_json(
                    method="GET", url=base + path, access_token=access_token
                )
                report["publisher_checks"][name] = {
                    "ok": True,
                    "items_returned": _items_count(result),
                }
            except Exception as exc:
                report["publisher_checks"][name] = {
                    "ok": False,
                    "error": f"{type(exc).__name__}: {str(exc)[:350]}",
                }
    else:
        report["warnings"].append(
            "No publisher access token is present. Board/Pin OAuth permissions cannot be live-tested."
        )

    trends_token = os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN", "").strip()
    trends_scopes = _scopes(os.getenv("PINTEREST_TRENDS_GRANTED_SCOPES"))
    if not trends_token and client_id and client_secret:
        try:
            token_data = request_trends_token(
                client_id=client_id, client_secret=client_secret
            )
            trends_token = str(token_data.get("access_token") or "")
            trends_scopes = _scopes(token_data.get("scope"))
            report["trends_token_obtained_in_memory"] = bool(trends_token)
        except Exception as exc:
            report["trends_token_obtained_in_memory"] = False
            report["trends_checks"]["authentication"] = {
                "ok": False,
                "error": f"{type(exc).__name__}: {str(exc)[:350]}",
            }

    if not trends_token and access_token:
        # Match the worker's documented backward-compatible OAuth fallback.
        trends_token = access_token
        trends_scopes = recorded_scopes
        report["trends_token_source"] = "publisher OAuth token fallback"
    elif trends_token:
        report["trends_token_source"] = "dedicated Trends token"
    if trends_token:
        previous = os.environ.get("PINTEREST_TRENDS_ACCESS_TOKEN")
        os.environ["PINTEREST_TRENDS_ACCESS_TOKEN"] = trends_token
        try:
            for name, check in (
                ("growing_keywords", lambda: fetch_trending_keywords(region="US", trend_type="growing", limit=5)),
                ("shopping_categories", lambda: fetch_trending_product_categories(region="US", engagement_type="OUTBOUND_CLICK")),
            ):
                try:
                    result = check()
                    count = len(result.get("trends", [])) if name == "growing_keywords" and isinstance(result, dict) else _items_count(result)
                    report["trends_checks"][name] = {"ok": True, "items_returned": count}
                except Exception as exc:
                    report["trends_checks"][name] = {
                        "ok": False,
                        "error": f"{type(exc).__name__}: {str(exc)[:350]}",
                    }
        finally:
            if previous is None:
                os.environ.pop("PINTEREST_TRENDS_ACCESS_TOKEN", None)
            else:
                os.environ["PINTEREST_TRENDS_ACCESS_TOKEN"] = previous
    elif "authentication" not in report["trends_checks"]:
        report["warnings"].append(
            "Pinterest Trends is not configured: no Trends token or app credentials are present."
        )

    report["trends_scope_recorded"] = sorted(trends_scopes)
    return report


def main() -> int:
    load_env()
    print("JRC Market Hunter — Pinterest access audit")
    print("Sanitized report. No tokens/secrets printed; no boards or Pins created.")
    try:
        report = collect_report()
    except Exception as exc:
        print(f"FAIL audit: {type(exc).__name__}: {str(exc)[:700]}")
        return 1

    print(f"API environment: {report['environment']}")
    print(f"Configured access tier: {report['configured_access_tier']} (approval independently verified: no)")
    print(
        "App credentials: "
        f"app ID {'present' if report['app_id_present'] else 'missing'}, "
        f"app secret {'present' if report['app_secret_present'] else 'missing'}"
    )
    print(
        "Publisher OAuth: "
        f"access token {'present' if report['publisher_access_token_present'] else 'missing'}, "
        f"refresh token {'present' if report['publisher_refresh_token_present'] else 'missing'}, "
        f"automatic refresh {'configured' if report['publisher_auto_refresh_configured'] else 'not configured'}"
    )
    print("Recorded publisher scopes: " + (", ".join(report["publisher_scope_recorded"]) or "not recorded"))
    for scope, granted in report["publisher_write_scopes_recorded"].items():
        print(f"Recorded {scope}: {'yes' if granted else 'no / not recorded'}")

    for name, result in report["publisher_checks"].items():
        if result["ok"]:
            print(f"PASS {name}: GET succeeded; items returned={result['items_returned']}")
        else:
            print(f"FAIL {name}: {result['error']}")

    if report.get("trends_token_source"):
        print("Trends token source: " + report["trends_token_source"])
    if report.get("trends_token_obtained_in_memory") is not None:
        print("Trends client-credentials token: " + ("obtained in memory" if report["trends_token_obtained_in_memory"] else "failed"))
    print("Recorded/current Trends scopes: " + (", ".join(report["trends_scope_recorded"]) or "not recorded"))
    for name, result in report["trends_checks"].items():
        if result["ok"]:
            print(f"PASS {name}: GET succeeded; items returned={result['items_returned']}")
        else:
            print(f"FAIL {name}: {result['error']}")
    for warning in report["warnings"]:
        print("NOTE " + warning)

    publisher_ok = bool(report["publisher_checks"]) and all(
        result["ok"] for result in report["publisher_checks"].values()
    )
    trends_ok = bool(report["trends_checks"]) and any(
        result["ok"] for result in report["trends_checks"].values()
    )
    print("\nPublisher read access: " + ("verified" if publisher_ok else "not fully verified"))
    print("Pinterest Trends access: " + ("verified" if trends_ok else "not verified"))
    print("Write scopes are reported only when saved from an OAuth grant/refresh; no write operation was attempted.")
    return 0 if publisher_ok or trends_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
