#!/usr/bin/env python3
"""Read-only live verification of JRC's Pinterest Trends API connection.

Run from the repository root:
    .venv/bin/python agent/verify_pinterest_connection.py

This script makes Pinterest GET requests only. It does not write to Supabase,
create boards, publish Pins, or print credentials.
"""
from __future__ import annotations

import os
import sys

from worker import get_pinterest_trends_access_token, load_env
from pinterest_trends import (
    fetch_featured_topics,
    fetch_product_category_details,
    fetch_trending_keywords,
    fetch_trending_product_categories,
)


def collect_live_report() -> dict:
    """Call the official Trends endpoints and return a sanitized diagnostic report."""
    get_pinterest_trends_access_token()
    report = {
        "environment": os.getenv("PINTEREST_ENVIRONMENT", "production").strip().lower(),
        "access_tier": os.getenv("PINTEREST_ACCESS_TIER", "trial").strip().lower(),
        "rankings": {},
        "details_count": 0,
        "related_searches": [],
        "keyword_count": 0,
        "featured_topic_count": 0,
        "top_featured_topics": [],
        "successful_checks": [],
        "errors": [],
    }

    categories = []
    for metric in ("ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"):
        try:
            rows = fetch_trending_product_categories(
                region="US",
                engagement_type=metric,
            )
            report["rankings"][metric] = rows
            report["successful_checks"].append("shopping categories: " + metric)
            categories.extend(
                str(row.get("product_category") or "").strip()
                for row in rows
                if row.get("product_category")
            )
        except Exception as exc:
            report["errors"].append({
                "source": "shopping categories: " + metric,
                "error": str(exc)[:500],
            })

    unique_categories = list(dict.fromkeys(categories))[:20]
    if unique_categories:
        try:
            details = fetch_product_category_details(
                unique_categories,
                region="US",
                lookback_window=365,
                engagement_type="ENGAGEMENT",
            )
            report["details_count"] = len(details)
            report["successful_checks"].append("shopping category details")
            related = []
            for row in details:
                for value in row.get("related_searches") or []:
                    text = str(value).strip()
                    if text and text not in related:
                        related.append(text)
            report["related_searches"] = related[:20]
        except Exception as exc:
            report["errors"].append({
                "source": "shopping category details",
                "error": str(exc)[:500],
            })

    try:
        featured = fetch_featured_topics(region="US", interest="ALL")
        report["featured_topic_count"] = len(featured)
        report["top_featured_topics"] = [
            str(row.get("title") or "").strip()
            for row in featured[:5]
            if isinstance(row, dict) and row.get("title")
        ]
        report["successful_checks"].append("featured topics")
    except Exception as exc:
        report["errors"].append({
            "source": "featured topics",
            "error": str(exc)[:500],
        })

    try:
        keywords = fetch_trending_keywords(
            region="US",
            trend_type="growing",
            limit=50,
        )
        trends = keywords.get("trends", []) if isinstance(keywords, dict) else []
        report["keyword_count"] = len(trends) if isinstance(trends, list) else 0
        report["successful_checks"].append("growing keywords")
        report["top_keywords"] = [
            str(row.get("keyword") or "").strip()
            for row in trends[:10]
            if isinstance(row, dict) and row.get("keyword")
        ] if isinstance(trends, list) else []
    except Exception as exc:
        report["errors"].append({
            "source": "growing keywords",
            "error": str(exc)[:500],
        })

    if not report["successful_checks"]:
        messages = "; ".join(
            f"{item['source']}: {item['error']}"
            for item in report["errors"]
        )
        raise RuntimeError("No Pinterest Trends endpoint succeeded. " + messages)
    return report


def main() -> int:
    load_env()
    print("JRC Market Hunter — Pinterest live connection check")
    print("Read-only test; no Supabase writes, board creation, or Pin publishing.")
    try:
        report = collect_live_report()
    except Exception as exc:
        print("FAIL: " + str(exc)[:1500])
        return 1

    print(f"Environment: {report['environment']}")
    print(f"Access tier configured: {report['access_tier']}")
    print("Successful endpoint checks: " + ", ".join(report["successful_checks"]))
    for metric in ("OUTBOUND_CLICK", "ENGAGEMENT", "SAVE"):
        rows = report["rankings"].get(metric)
        if rows is None:
            print(f"{metric}: unavailable")
            continue
        print(f"{metric}: {len(rows)} categories")
        for row in rows[:5]:
            category = str(row.get("product_category") or "Unknown")
            change = row.get("pct_change_mom")
            relative = row.get("percent_relative_volume")
            print(f"  - {category}: month change={change}, relative volume={relative}")

    print(f"Category detail records: {report['details_count']}")
    if report["related_searches"]:
        print("Related searches: " + ", ".join(report["related_searches"][:10]))
    print(f"Featured topics: {report['featured_topic_count']}")
    if report["top_featured_topics"]:
        print("Top featured topics: " + ", ".join(report["top_featured_topics"]))
    print(f"Growing keyword trends: {report['keyword_count']}")
    if report.get("top_keywords"):
        print("Top growing keywords: " + ", ".join(report["top_keywords"][:10]))

    for item in report["errors"]:
        print(f"WARNING {item['source']}: {item['error']}")
    print("Pinterest live read test completed. Results above are platform interest signals, not sales.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
