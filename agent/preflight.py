#!/usr/bin/env python3
"""Read-only preflight for the JRC Market Hunter Supabase deployment.

This checks required PostgREST columns and the configured Storage bucket.
It never inserts, updates, deletes, uploads, or prints credentials.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIGRATIONS = ROOT.parent / "supabase" / "migrations"

BASE_SCHEMA_MIGRATION = "202611010001_initial_schema.sql"

REQUIRED_MIGRATIONS = (
    "202612060001_agent_market_hunter.sql",
    "202612060002_product_scout.sql",
    "202612060003_research_signal_product_scout.sql",
    "202612060004_amazon_signal_evidence.sql",
    "202612060005_pin_draft_candidate_status.sql",
    "202612060006_agent_guide_drafts.sql",
    "202612060007_agent_decision_feedback.sql",
    "202612060008_pin_decision_feedback.sql",
    "202612060009_pinterest_publish_queue.sql",
    "202612060010_pinterest_pin_analytics.sql",
    "202612060011_manual_pin_uploads.sql",
    "202612060012_daily_pin_plan.sql",
    "202612160001_manual_upload_copy_tracking.sql",
    "202612190001_expand_informational_pin_capacity.sql",
    "202612190002_agent_board_registry.sql",
    "202612190003_affiliate_link_staging.sql",
    "202612190004_enable_jrc_finds_realtime.sql",
)

# A zero-row select validates the columns without reading user content.
REQUIRED_COLUMNS = {
    "agent_tasks": "id,task_type,status,input,started_at,created_at,approved_by,approved_at",
    "agent_research_runs": "id,run_type,status,metrics,created_at",
    "agent_opportunities": "id,niche,opportunity_title,score,evidence,source_urls,last_seen_at",
    "agent_research_items": "id,run_id,opportunity_id,source_name,source_url,headline,summary,metadata,observed_at",
    "agent_product_candidates": "id,opportunity_id,research_item_id,product_title,status,marketplace,amazon_search_url,affiliate_status,affiliate_url,affiliate_link_verified_at",
    "pinterest_pins": "id,product_candidate_id,opportunity_id,agent_generated,status,image_url,title,creative_angle,article_id,destination_url,board_name,pinterest_board_id,pinterest_pin_id,publish_attempted_at,publish_error,pinterest_url,published_at,publish_environment,publish_access_tier,manual_published_at,manual_pinterest_url,manual_upload_copied_at,planned_publish_date,daily_slot,daily_slot_position",
    "articles": "id,product_candidate_id,opportunity_id,agent_generated,title,slug,status,content",
    "pinterest_pin_analytics": "id,pin_id,pinterest_pin_id,period_start,period_end,metrics,fetched_at",
    "media_assets": "id,bucket,storage_path,public_url,alt_text,mime_type,file_size",
    "agent_activity_logs": "id,task_id,actor_type,action,details",
    "agent_decision_feedback": "id,opportunity_id,pin_id,decision,reason_category,reason_notes,opportunity_title_snapshot,niche_snapshot,created_at,reviewed_at",
    "agent_board_settings": "board_name,slug,description,daily_target,is_active,created_at,updated_at",
}


def storage_bucket_exists(base_url: str, key: str) -> bool:
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/storage/v1/bucket/jrc-pins",
        headers=headers,
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        response.read()
        return 200 <= response.status < 300



def pinterest_publisher_config_status() -> str:
    """Describe Trends and publishing configuration without exposing credentials."""
    client_credentials = all(os.getenv(key, "").strip() for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET"
    ))
    trends_token = os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN", "").strip()
    publisher_token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    publisher_refresh = bool(os.getenv("PINTEREST_REFRESH_TOKEN", "").strip())
    environment = os.getenv("PINTEREST_ENVIRONMENT", "production").strip().casefold()
    access_tier = os.getenv("PINTEREST_ACCESS_TIER", "trial").strip().casefold()
    if environment not in {"sandbox", "production"}:
        return "invalid publisher environment setting (use sandbox or production)"
    if access_tier not in {"trial", "standard"}:
        return "invalid access tier setting (use trial or standard; Standard must be explicitly approved by Pinterest)"

    if client_credentials or trends_token:
        trends_status = "Pinterest Trends Client Credentials configured (live API access still needs verification)"
    elif publisher_token:
        trends_status = "Pinterest Trends may use the existing OAuth token"
    else:
        trends_status = "Pinterest Trends not configured"

    if publisher_refresh:
        publisher_status = f"publisher OAuth refresh configured ({environment} / {access_tier})"
    elif publisher_token:
        publisher_status = f"publisher access token present ({environment} / {access_tier}); automatic refresh is not configured"
    else:
        publisher_status = "publisher OAuth not configured (publishing remains unavailable)"

    return trends_status + "; " + publisher_status


def main() -> int:
    # Reuse the worker's local .env parser without starting the worker.
    from worker import db, load_env

    load_env()
    base_url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not key:
        print("FAIL configuration: SUPABASE_URL and a server-side Supabase key are required")
        return 1
    if not base_url.startswith("https://"):
        print("FAIL configuration: SUPABASE_URL must use HTTPS")
        return 1

    failures = 0
    base_schema_path = MIGRATIONS / BASE_SCHEMA_MIGRATION
    if base_schema_path.is_file():
        print(f"PASS base schema prerequisite: {BASE_SCHEMA_MIGRATION} is present")
    else:
        failures += 1
        print(f"FAIL base schema prerequisite: {BASE_SCHEMA_MIGRATION} is missing")

    missing_migrations = [name for name in REQUIRED_MIGRATIONS if not (MIGRATIONS / name).is_file()]
    if missing_migrations:
        failures += 1
        print("FAIL migration files: " + ", ".join(missing_migrations))
    else:
        print(f"PASS migration files: all {len(REQUIRED_MIGRATIONS)} agent migrations are present")

    for table, columns in REQUIRED_COLUMNS.items():
        try:
            db(table, "GET", None, f"select={columns}&limit=0")
            print(f"PASS schema access: {table}")
        except Exception as exc:
            failures += 1
            # Error text is bounded and credentials are never included in the URL.
            print(f"FAIL schema access: {table} ({type(exc).__name__}: {str(exc)[:220]})")

    try:
        if storage_bucket_exists(base_url, key):
            print("PASS storage bucket: jrc-pins is reachable")
        else:
            failures += 1
            print("FAIL storage bucket: jrc-pins did not return a success response")
    except Exception as exc:
        failures += 1
        print(f"FAIL storage bucket: {type(exc).__name__}: {str(exc)[:220]}")

    print("INFO Pinterest publisher: " + pinterest_publisher_config_status())

    if failures:
        print(f"Preflight failed: {failures} check(s) need attention. No data was changed.")
        return 1
    print("Preflight passed. Checks were read-only; no data or files were changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
