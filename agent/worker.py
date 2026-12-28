#!/usr/bin/env python3
"""JRC Market Hunter worker: research, original content, rendering, and approved Pin publishing.

Research scores are heuristics, not sales forecasts. Product facts and affiliate
eligibility remain unverified until supported by an authorized source. Pinterest
publishing is only queued by an authenticated admin approval and uses official API access.
"""
from __future__ import annotations

import json
import io
import math
import os
import re
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"


def load_env() -> None:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))



def persist_local_env(values: dict[str, str]) -> None:
    """Atomically persist rotated OAuth credentials to the private local .env file."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    pending = dict(values)
    output = []
    for line in lines:
        key, separator, _value = line.partition("=")
        if separator and key.strip() in pending:
            name = key.strip()
            output.append(f"{name}={pending.pop(name)}")
        else:
            output.append(line)
    output.extend(f"{key}={value}" for key, value in pending.items())
    temp_path = ENV_FILE.with_name(ENV_FILE.name + ".tmp")
    temp_path.write_text("\n".join(output) + "\n", encoding="utf-8")
    os.chmod(temp_path, 0o600)
    os.replace(temp_path, ENV_FILE)
    os.chmod(ENV_FILE, 0o600)
    for key, value in values.items():
        os.environ[key] = str(value)


def get_pinterest_access_token() -> str:
    """Use a configured token, refreshing it before expiry when OAuth credentials exist."""
    access_token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip()
    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("PINTEREST_REFRESH_TOKEN", "").strip()
    expires_raw = os.getenv("PINTEREST_ACCESS_TOKEN_EXPIRES_AT", "").strip()
    try:
        expires_at = float(expires_raw) if expires_raw else 0
    except ValueError:
        expires_at = 0

    if client_id and client_secret and refresh_token and (
        not access_token or not expires_at or expires_at <= time.time() + 300
    ):
        refreshed = refresh_access_token(
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )
        new_values = {
            "PINTEREST_ACCESS_TOKEN": str(refreshed["access_token"]),
            "PINTEREST_ACCESS_TOKEN_EXPIRES_AT": str(refreshed["access_token_expires_at"]),
        }
        if refreshed.get("refresh_token"):
            new_values["PINTEREST_REFRESH_TOKEN"] = str(refreshed["refresh_token"])
        if refreshed.get("refresh_token_expires_at"):
            new_values["PINTEREST_REFRESH_TOKEN_EXPIRES_AT"] = str(refreshed["refresh_token_expires_at"])
        if refreshed.get("scope"):
            new_values["PINTEREST_GRANTED_SCOPES"] = str(refreshed["scope"])
        persist_local_env(new_values)
        access_token = str(refreshed["access_token"])

    if not access_token:
        raise PinterestPublishError(
            "Pinterest OAuth is not configured. Add an authorized access token or app ID, app secret, and refresh token."
        )
    return access_token



def get_optional_user_pinterest_token() -> str:
    """Return a user-authorized token when configured; never force app-token access."""
    has_access = bool(os.getenv("PINTEREST_ACCESS_TOKEN", "").strip())
    has_refresh = all(os.getenv(key, "").strip() for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET", "PINTEREST_REFRESH_TOKEN"
    ))
    return get_pinterest_access_token() if has_access or has_refresh else ""


def get_pinterest_trends_access_token() -> str:
    """Use a least-privilege Client Credentials token for Trends, refreshing it as needed."""
    trends_token = os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN", "").strip()
    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip()
    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip()
    expires_raw = os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN_EXPIRES_AT", "").strip()
    try:
        expires_at = float(expires_raw) if expires_raw else 0
    except ValueError:
        expires_at = 0

    if client_id and client_secret and (
        not trends_token or not expires_at or expires_at <= time.time() + 300
    ):
        try:
            refreshed = request_trends_token(
                client_id=client_id,
                client_secret=client_secret,
            )
        except PinterestTrendsAuthError:
            user_token = get_optional_user_pinterest_token()
            if not user_token:
                raise
            os.environ["PINTEREST_TRENDS_ACCESS_TOKEN"] = user_token
            return user_token
        values = {
            "PINTEREST_TRENDS_ACCESS_TOKEN": str(refreshed["access_token"]),
            "PINTEREST_TRENDS_ACCESS_TOKEN_EXPIRES_AT": str(refreshed["access_token_expires_at"]),
            "PINTEREST_TRENDS_GRANTED_SCOPES": str(refreshed.get("scope") or "user_accounts:read"),
        }
        persist_local_env(values)
        trends_token = str(refreshed["access_token"])

    # Backward compatibility: an existing user-authorized OAuth token can still
    # serve Trends if no app-level Client Credentials are configured.
    if not trends_token:
        trends_token = get_optional_user_pinterest_token()
    if not trends_token:
        raise PinterestPublishError("Pinterest Trends requires an authorized access token.")
    os.environ["PINTEREST_TRENDS_ACCESS_TOKEN"] = trends_token
    return trends_token


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def request(url: str, method: str = "GET", payload: dict | None = None) -> bytes:
    headers = {"User-Agent": "JRC-Market-Hunter/0.1 (personal research agent)"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read()


def db(table: str, method: str = "GET", payload: dict | list | None = None, query: str = ""):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    # New Supabase secret keys are opaque API keys, not JWTs. Send them
    # only in the apikey header. Legacy service_role JWTs still use both.
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not key:
        raise RuntimeError("Missing SUPABASE_SECRET_KEY (or legacy SUPABASE_SERVICE_ROLE_KEY)")
    url = f"{base}/rest/v1/{table}" + (f"?{query}" if query else "")
    prefer = "return=representation"
    if "on_conflict=" in query:
        prefer += ",resolution=merge-duplicates"
    headers = {
        "apikey": key,
        "Prefer": prefer,
    }
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        **headers, "Content-Type": "application/json"
    }, method=method)

    # Retry only reads. Replaying POST/PATCH after a timeout can duplicate a
    # successful insert or make a conditional task claim appear to be lost.
    attempts = max(1, min(4, int(os.getenv("SUPABASE_GET_RETRIES", "2")) + 1)) if method == "GET" else 1
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            retryable = exc.code in (408, 429, 500, 502, 503, 504)
            if not retryable or attempt + 1 >= attempts:
                # PostgREST returns a useful JSON error body (for example,
                # PGRST100 with the exact filter/column issue). urllib's
                # default HTTPError string hides that detail, making worker
                # failures impossible to diagnose from service logs.
                try:
                    detail = exc.read().decode("utf-8", errors="replace").strip()
                except Exception:
                    detail = ""
                detail = detail[:600] if detail else "No response body"
                raise RuntimeError(
                    f"Supabase {method} on {table} failed (HTTP {exc.code}): {detail}"
                ) from exc
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt + 1 >= attempts:
                raise
        delay = min(8, 2 ** attempt)
        time.sleep(delay)
    raise RuntimeError("Supabase read retry loop exited unexpectedly")


def db_all(table: str, query: str = "", *, page_size: int = 1000,
           max_rows: int = 10000) -> list[dict]:
    """Read a bounded PostgREST result set across pages.

    Supabase projects commonly enforce a 1,000-row API cap even when a query
    asks for more. Explicit offset pagination keeps market selection, board
    inventory, and analytics correct as the project grows.
    """
    page_size = max(1, min(1000, int(page_size)))
    max_rows = max(page_size, min(50000, int(max_rows)))
    base_query = re.sub(r"(^|&)limit=\d+", "", str(query or ""))
    base_query = re.sub(r"(^|&)offset=\d+", "", base_query).strip("&")
    rows: list[dict] = []
    for offset in range(0, max_rows, page_size):
        parts = [base_query] if base_query else []
        parts.extend((f"limit={page_size}", f"offset={offset}"))
        page = db(table, "GET", None, "&".join(parts)) or []
        rows.extend(page)
        if len(page) < page_size:
            break
    return rows


from research_scoring import score_term, score_with_evidence, qualify_trend_led_market
from opportunity_dedup import find_duplicate_opportunity
from pinterest_trends import (fetch_trending_keywords, to_research_items,
                              fetch_trending_product_categories, fetch_product_category_details,
                              to_product_category_items, fetch_featured_topics,
                              to_featured_topic_items)
from content_pipeline import build_daily_topic_pin_drafts, build_informational_pin_drafts, build_pin_drafts, category_checks, is_usable_market_term
from article_pipeline import build_opportunity_article_draft
from research_sources import collect_google_suggestions, parse_google_approx_traffic
from product_evidence import opportunity_source_fields, should_auto_scout, next_render_attempt, verified_amazon_product_url, verified_amazon_affiliate_url, is_amazon_host
from daily_pin_plan import build_daily_assignments, normalize_topic_family
from daily_topic_strategy import choose_active_topics, normalize_market_family
from board_strategy import board_for_topic, board_description
from pinterest_publisher import find_or_create_board, create_image_pin, refresh_access_token, PinterestPublishError
from pinterest_trends_auth import PinterestTrendsAuthError, request_trends_token
from pixabay_images import find_pixabay_photo
from featured_guides import guide_for
from daily_trends import publish_if_due
from openverse_images import OpenverseImageError, find_openverse_photo, has_verified_photo_provenance


def collect_google_trends() -> list[dict]:
    url = "https://trends.google.com/trending/rss?geo=US"
    xml_data = request(url)
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or url).strip()
        description = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        description = re.sub(r"\s+", " ", description).strip()
        if title:
            traffic_node = next(
                (node for node in item if str(node.tag).rsplit("}", 1)[-1] == "approx_traffic"),
                None,
            )
            approx_traffic = parse_google_approx_traffic(
                traffic_node.text if traffic_node is not None else None
            )
            metadata = {
                "record_type": "google_trending_topic",
                "evidence_limit": (
                    "Approximate Google Trends RSS traffic; not category search volume, "
                    "purchase intent, or sales confirmation."
                ),
            }
            if approx_traffic is not None:
                metadata["approx_traffic"] = approx_traffic
            items.append({
                "title": title, "url": link, "summary": description[:900],
                "source": "Google Trends RSS", "metadata": metadata,
            })
    return items


def queue_automatic_product_scout(opportunity_id: str, run_id: str, score: float, source_name: str) -> None:
    """Queue up to five high-intent opportunities from assessed trend sources."""
    if not should_auto_scout(
        score, source_name,
        enabled=os.getenv("ENABLE_AUTO_PRODUCT_SCOUT", "false").strip().lower() in {"1", "true", "yes", "on"},
    ):
        return
    candidate_query = "select=id&opportunity_id=eq." + urllib.parse.quote(str(opportunity_id), safe="") + "&limit=1"
    if db("agent_product_candidates", "GET", None, candidate_query):
        return
    pending_query = (
        "select=id&task_type=eq.product_scout&status=in.(pending,in_progress)"
        "&input->>opportunity_id=eq." + urllib.parse.quote(str(opportunity_id), safe="") + "&limit=1"
    )
    if db("agent_tasks", "GET", None, pending_query):
        return
    run_query = "select=id&task_type=eq.product_scout&input->>run_id=eq." + urllib.parse.quote(str(run_id), safe="")
    if len(db("agent_tasks", "GET", None, run_query) or []) >= 5:
        return
    db("agent_tasks", "POST", {
        "task_type": "product_scout",
        "status": "pending",
        "input": {"opportunity_id": opportunity_id, "run_id": run_id, "requested_from": "automatic_market_hunter"},
    })

def get_or_create_research_run(task: dict, run_type: str, sources_attempted: int) -> dict:
    """Reuse the run created by this task when recovering an interrupted scan."""
    task_id = urllib.parse.quote(str(task["id"]), safe="")
    existing = db(
        "agent_research_runs", "GET", None,
        "select=id&run_type=eq." + urllib.parse.quote(run_type, safe="")
        + "&metrics->>task_id=eq." + task_id + "&limit=1",
    )
    if existing:
        run_id = existing[0]["id"]
        db("agent_research_runs", "PATCH", {
            "status": "running",
            "started_at": now(),
            "completed_at": None,
            "error_message": None,
            "metrics": {"task_id": task["id"], "sources_attempted": sources_attempted},
        }, f"id=eq.{run_id}")
        return {"id": run_id}
    created = db("agent_research_runs", "POST", {
        "run_type": run_type,
        "status": "running",
        "started_at": now(),
        "metrics": {"task_id": task["id"], "sources_attempted": sources_attempted},
    })
    if not created:
        raise RuntimeError("Research run insert returned no row")
    return created[0]



def compact_evidence_metadata(metadata: dict | None) -> dict:
    """Keep only compact trend evidence needed for scoring and audit history."""
    if not isinstance(metadata, dict):
        return {}
    compact = {}
    for key in ("record_type", "metrics", "metrics_highlights", "approx_traffic", "evidence_limit"):
        value = metadata.get(key)
        if value is not None:
            compact[key] = value
    series = metadata.get("time_series")
    if isinstance(series, dict):
        compact["time_series"] = dict(
            sorted(series.items(), key=lambda item: str(item[0]))[-24:]
        )
    elif isinstance(series, list):
        compact["time_series"] = series[-24:]
    return compact


def merge_evidence_metadata(previous: dict | None, incoming: dict | None,
                            observed_at: str, source: str) -> dict:
    """Preserve compact metadata and build a bounded daily traffic series."""
    old = compact_evidence_metadata(previous)
    new = compact_evidence_metadata(incoming)
    merged = {**old, **new}
    if source == "Google Trends RSS" and isinstance(new.get("approx_traffic"), (int, float)):
        series = old.get("time_series")
        series = dict(series) if isinstance(series, dict) else {}
        series[str(observed_at)] = float(new["approx_traffic"])
        merged["time_series"] = dict(sorted(series.items(), key=lambda item: str(item[0]))[-24:])
    return compact_evidence_metadata(merged)


def upsert_opportunity(item: dict, run_id: str) -> bool:
    """Save every raw signal; create/update an opportunity only when qualified."""
    title = item["title"][:240]
    score, kind, why, niche = score_term(title)
    niche, why = qualify_trend_led_market(item.get("source"), item.get("metadata") or {}, why, niche)
    opportunity_id = None

    if niche:
        # Prefer exact identity, then cautiously match near-duplicate wording
        # within the same category. Distinct product types are never merged.
        encoded_title = urllib.parse.quote(title, safe="")
        encoded_niche = urllib.parse.quote(niche, safe="")
        existing = db(
            "agent_opportunities",
            query=f"select=id,opportunity_title,evidence,source_urls&niche=eq.{encoded_niche}&opportunity_title=eq.{encoded_title}&limit=1",
        )
        if not existing:
            nearby = db(
                "agent_opportunities", "GET", None,
                f"select=id,opportunity_title,evidence,source_urls&niche=eq.{encoded_niche}&order=last_seen_at.desc&limit=250",
            )
            duplicate = find_duplicate_opportunity(title, nearby or [])
            if duplicate:
                existing = [duplicate]
        observed_at = now()
        incoming_evidence = {
            "source": item["source"],
            "headline": title,
            "summary": item["summary"],
            "source_url": item["url"],
            "observed_at": observed_at,
            "first_seen_at": observed_at,
            "last_seen_at": observed_at,
            "metadata": merge_evidence_metadata(
                {}, item.get("metadata"), observed_at, str(item.get("source") or "")
            ),
        }
        if existing:
            opportunity_id = existing[0]["id"]
            # Preserve independent discovery signals across scans. Deduplicate
            # by source + URL + headline, and cap history to keep rows bounded.
            evidence = list(existing[0].get("evidence") or [])
            evidence_key = (incoming_evidence["source"], incoming_evidence["source_url"], title.casefold())
            known_evidence = {
                (str(entry.get("source") or ""), str(entry.get("source_url") or entry.get("url") or ""),
                 str(entry.get("headline") or "").casefold())
                for entry in evidence if isinstance(entry, dict)
            }
            if evidence_key not in known_evidence:
                evidence.append(incoming_evidence)
            else:
                # Refresh last-seen time while preserving original discovery time.
                for entry in evidence:
                    if not isinstance(entry, dict):
                        continue
                    existing_key = (
                        str(entry.get("source") or ""),
                        str(entry.get("source_url") or entry.get("url") or ""),
                        str(entry.get("headline") or "").casefold(),
                    )
                    if existing_key == evidence_key:
                        entry.setdefault("first_seen_at", entry.get("observed_at") or observed_at)
                        entry["last_seen_at"] = observed_at
                        entry["observed_at"] = observed_at
                        entry["metadata"] = merge_evidence_metadata(
                            entry.get("metadata"), item.get("metadata"), observed_at,
                            str(item.get("source") or ""),
                        )
                        break
            evidence = evidence[-30:]
            source_urls = list(existing[0].get("source_urls") or [])
            if item["url"] and item["url"] not in source_urls:
                source_urls.append(item["url"])
            source_urls = source_urls[-50:]
        else:
            opportunity_id = None
            evidence = [incoming_evidence]
            source_urls = [item["url"]] if item["url"] else []

        # Score against the complete evidence set on both first discovery and
        # later scans. Previously first-discovery evidence stayed at the base
        # score until a subsequent scan happened.
        score, why = score_with_evidence(score, why, evidence)
        canonical_title = (existing[0].get("opportunity_title") if existing else None) or title
        opportunity_payload = {
            "niche": niche,
            "opportunity_title": canonical_title,
            "opportunity_type": kind,
            "score": score,
            "score_explanation": why,
            "evidence": evidence,
            "source_urls": source_urls,
            "last_seen_at": observed_at,
        }
        if existing:
            db("agent_opportunities", "PATCH", opportunity_payload, f"id=eq.{opportunity_id}")
        else:
            created = db("agent_opportunities", "POST", opportunity_payload)
            opportunity_id = created[0]["id"]

    # Nullable opportunity_id is intentional: it preserves trends that have
    # not yet matched a known product category for future niche discovery.
    metadata = dict(item.get("metadata") or {})
    metadata.update({
        "score_explanation": why,
        "qualified": bool(niche),
        "signal_score": score,
        "category": niche or "Unclassified",
        "record_type": metadata.get("record_type") or "raw_trend_signal",
    })
    research_filter = (
        "select=id&run_id=eq." + urllib.parse.quote(str(run_id), safe="")
        + "&source_name=eq." + urllib.parse.quote(str(item["source"]), safe="")
        + "&headline=eq." + urllib.parse.quote(title, safe="") + "&limit=1"
    )
    research_existing = db("agent_research_items", "GET", None, research_filter)
    research_payload = {
        "run_id": run_id,
        "opportunity_id": opportunity_id,
        "source_name": item["source"],
        "source_url": item["url"],
        "headline": title,
        "summary": item["summary"],
        "metadata": metadata,
    }
    if research_existing:
        db("agent_research_items", "PATCH", research_payload,
           f"id=eq.{research_existing[0]['id']}")
    else:
        db("agent_research_items", "POST", research_payload)
    source_name = str(item.get("source") or "").strip()
    # Pinterest category aggregates are useful context, but only qualified
    # keyword/related-search signals should advance to product scouting.
    pinterest_product_lead = (
        source_name == "Pinterest Trends API"
        and metadata.get("record_type") in {
            "pinterest_category_related_search",
            "pinterest_featured_related_search",
            "pinterest_trending_keyword",
        }
    )
    if opportunity_id and (not source_name.startswith("Pinterest") or pinterest_product_lead):
        queue_automatic_product_scout(opportunity_id, run_id, score, source_name)
    return bool(niche)


def process_user_topic_suggestion(task: dict) -> None:
    """Evaluate a user-supplied topic using the same qualification rules as market discovery."""
    options = task.get("input") or {}
    suggestion = str(options.get("suggestion") or "").strip()
    if not suggestion:
        raise ValueError("user_topic_suggestion task requires input.suggestion")
    if len(suggestion) > 240:
        raise ValueError("Topic suggestions must be 240 characters or fewer")
    run_rows = db("agent_research_runs", "POST", {
        "run_type": "user_suggestion",
        "status": "running",
        "started_at": now(),
        "metrics": {"requested_from": options.get("requested_from") or "admin"},
    })
    if not run_rows:
        raise RuntimeError("Could not create a research run for the topic suggestion")
    run_id = run_rows[0]["id"]
    try:
        qualified = upsert_opportunity({
            "title": suggestion,
            "url": "",
            "summary": "User-submitted idea evaluated by JRC Market Hunter.",
            "source": "User suggestion",
            "metadata": {"record_type": "user_suggestion"},
        }, run_id)
        result = {
            "suggestion": suggestion,
            "qualified_as_product_opportunity": bool(qualified),
            "run_id": run_id,
            "message": (
                "Qualified for further product research."
                if qualified else
                "Saved as a research signal but did not meet the current product-opportunity criteria."
            ),
        }
        db("agent_research_runs", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "summary": result["message"],
            "metrics": {"user_suggestion": suggestion, "qualified": bool(qualified)},
        }, f"id=eq.{run_id}")
        db("agent_tasks", "PATCH", {
            "status": "completed", "result": result, "completed_at": now(), "error_message": None,
        }, f"id=eq.{task['id']}")
        log(task["id"], "user_topic_suggestion_evaluated", result)
        print(f"[{now()}] User topic suggestion evaluated: {suggestion} (qualified={qualified})")
    except Exception as exc:
        message = str(exc)[:1500]
        db("agent_research_runs", "PATCH", {
            "status": "failed", "completed_at": now(), "error_message": message,
        }, f"id=eq.{run_id}")
        db("agent_tasks", "PATCH", {
            "status": "failed", "completed_at": now(), "error_message": message,
        }, f"id=eq.{task['id']}")
        log(task["id"], "user_topic_suggestion_failed", {"error": message})
        print(f"[{now()}] User topic suggestion failed: {message}")


def process_scan(task: dict) -> None:
    run = get_or_create_research_run(task, "market_scan", 2)
    try:
        source_errors = []
        signals = []
        try:
            signals.extend(collect_google_trends())
        except Exception as exc:
            source_errors.append({"source": "Google Trends RSS", "error": str(exc)[:500]})
        try:
            signals.extend(collect_google_suggestions())
        except Exception as exc:
            source_errors.append({"source": "Google Autocomplete", "error": str(exc)[:500]})
        deduplicated = {}
        for signal in signals:
            key = (str(signal.get("source") or ""), str(signal.get("title") or "").casefold())
            deduplicated.setdefault(key, signal)
        signals = list(deduplicated.values())
        if not signals:
            raise RuntimeError("All free discovery sources failed or returned no signals: " + json.dumps(source_errors))
        qualified_count = 0
        for signal in signals:
            if upsert_opportunity(signal, run["id"]):
                qualified_count += 1
        db("agent_research_runs", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "summary": f"Saved {len(signals)} unique free-source research signals; {qualified_count} qualified as consumer-product opportunities.",
            "metrics": {
                "signals_collected": len(signals),
                "raw_signals_saved": len(signals),
                "qualified_opportunities": qualified_count,
                "unclassified_or_context_flagged": len(signals) - qualified_count,
                "sources_attempted": 2,
                "sources_succeeded": 2 - len(source_errors),
                "source_errors": source_errors,
            },
        }, f"id=eq.{run['id']}")
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {"run_id": run["id"], "signals_collected": len(signals), "source_errors": source_errors},
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "market_scan_completed", {"run_id": run["id"], "signals": len(signals), "source_errors": source_errors})
        print(f"[{now()}] Scan complete: {len(signals)} signals")
    except Exception as exc:
        db("agent_research_runs", "PATCH", {
            "status": "failed", "completed_at": now(), "error_message": str(exc)[:1500]
        }, f"id=eq.{run['id']}")
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": str(exc)[:1500], "completed_at": now()
        }, f"id=eq.{task['id']}")
        log(task["id"], "market_scan_failed", {"error": str(exc)[:1500]})
        print(f"[{now()}] Scan failed: {exc}")


def log(task_id: str, action: str, details: dict) -> None:
    db("agent_activity_logs", "POST", {
        "task_id": task_id, "actor_type": "agent", "action": action, "details": details
    })


def recover_stale_tasks() -> None:
    # A task left in progress by a power loss is made pending again.
    stale_minutes = max(5, int(os.getenv("STALE_TASK_MINUTES", "60")))
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=stale_minutes)).isoformat()
    stale = db(
        "agent_tasks", "GET", None,
        "select=id,task_type,input&status=eq.in_progress&started_at=lt." +
        urllib.parse.quote(cutoff, safe=":"),
    )
    for task in stale or []:
        # Never blindly replay a publishing task after a crash: the remote
        # Pin may already exist even if the worker never saved its response.
        if task.get("task_type") == "pin_publish":
            pin_id = (task.get("input") or {}).get("pin_id")
            pins = db(
                "pinterest_pins", "GET", None,
                "select=id,status,pinterest_pin_id&id=eq." + urllib.parse.quote(str(pin_id), safe="") + "&limit=1",
            ) if pin_id else []
            pin = pins[0] if pins else None
            if pin and pin.get("status") == "published" and pin.get("pinterest_pin_id"):
                db("agent_tasks", "PATCH", {
                    "status": "completed", "completed_at": now(),
                    "result": {"pin_id": pin_id, "recovered": True},
                }, f"id=eq.{task['id']}&status=eq.in_progress")
            elif pin and pin.get("status") == "queued":
                # Status is still queued, so the worker never started the API flow.
                db("agent_tasks", "PATCH", {"status": "pending", "started_at": None},
                   f"id=eq.{task['id']}&status=eq.in_progress")
            else:
                if pin and pin.get("status") == "publishing":
                    db("pinterest_pins", "PATCH", {
                        "status": "publish_unknown",
                        "publish_error": "Worker stopped during a publishing attempt. Check Pinterest manually before retrying.",
                    }, f"id=eq.{pin_id}&status=eq.publishing")
                db("agent_tasks", "PATCH", {
                    "status": "failed", "completed_at": now(),
                    "error_message": "Publishing task stopped mid-flight. The remote outcome may be unknown; do not retry until checked in Pinterest.",
                }, f"id=eq.{task['id']}&status=eq.in_progress")
            continue
        # Re-check status during the update: the task may have completed after
        # the stale-task query. Never resurrect a task that is already finished.
        db(
            "agent_tasks", "PATCH", {"status": "pending", "started_at": None},
            f"id=eq.{task['id']}&status=eq.in_progress",
        )



def pinterest_keyword_trends_enabled(options: dict | None = None) -> bool:
    """Require a local operator opt-in; stale queued task flags cannot enable the restricted endpoint."""
    options = options or {}
    enabled = os.getenv("PINTEREST_TRENDS_KEYWORDS_ENABLED", "").strip().casefold() in {
        "1", "true", "yes", "on"
    }
    if not enabled:
        return False
    # An explicit per-task false can narrow the operator setting, never override it.
    if "include_keywords" in options:
        value = options.get("include_keywords")
        if isinstance(value, str):
            return value.strip().casefold() in {"1", "true", "yes", "on"}
        return bool(value)
    return True


def process_pinterest_trends_scan(task: dict) -> None:
    """Collect Pinterest shopping categories, featured topics, and optional keywords."""
    options = task.get("input") or {}
    sources_attempted = 5 + int(pinterest_keyword_trends_enabled(options))
    run = get_or_create_research_run(task, "pinterest_trends_scan", sources_attempted)
    try:
        get_pinterest_trends_access_token()
        region = str(options.get("region") or "US").upper()
        source_errors = []
        source_skips = []
        category_responses = []
        category_names = []

        # Three independent rankings reveal what is attracting engagement,
        # outbound clicks, and saves. A failure in one metric does not discard the others.
        for metric in ("ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"):
            try:
                rows = fetch_trending_product_categories(
                    region=region,
                    engagement_type=metric,
                    verticals=options.get("verticals"),
                    ages=options.get("ages"),
                    genders=options.get("genders"),
                )
                category_responses.append(rows)
                category_names.extend(
                    str(row.get("product_category") or "").strip()
                    for row in rows if row.get("product_category")
                )
            except Exception as exc:
                source_errors.append({"source": f"Pinterest shopping categories ({metric})", "error": str(exc)[:500]})

        details = []
        unique_categories = list(dict.fromkeys(category_names))[:20]
        if unique_categories:
            try:
                details = fetch_product_category_details(
                    unique_categories,
                    region=region,
                    lookback_window=int(options.get("lookback_window") or 365),
                    engagement_type="ENGAGEMENT",
                )
            except Exception as exc:
                source_errors.append({"source": "Pinterest shopping category details", "error": str(exc)[:500]})

        category_signals = to_product_category_items(category_responses, details, region=region)
        keyword_signals = []
        if pinterest_keyword_trends_enabled(options):
            try:
                keyword_response = fetch_trending_keywords(
                    region=region,
                    trend_type=str(options.get("trend_type") or "growing"),
                    limit=max(1, min(int(options.get("limit") or 50), 50)),
                    interests=options.get("interests"),
                    genders=options.get("genders"),
                    ages=options.get("ages"),
                    normalize_against_group=bool(options.get("normalize_against_group", False)),
                )
                keyword_signals = to_research_items(
                    keyword_response,
                    region=region,
                    trend_type=str(options.get("trend_type") or "growing"),
                )
            except Exception as exc:
                source_errors.append({"source": "Pinterest trending keywords", "error": str(exc)[:500]})
        else:
            source_skips.append({
                "source": "Pinterest trending keywords",
                "reason": "Optional endpoint is disabled until this app's access is confirmed; enable with PINTEREST_TRENDS_KEYWORDS_ENABLED=true.",
            })

        featured_signals = []
        if options.get("include_featured_topics", True):
            try:
                featured_interest = str(options.get("featured_interest") or "ALL")
                featured_rows = fetch_featured_topics(region=region, interest=featured_interest)
                featured_signals = to_featured_topic_items(
                    featured_rows, region=region, interest=featured_interest
                )
            except Exception as exc:
                source_errors.append({"source": "Pinterest featured topics", "error": str(exc)[:500]})

        signals = category_signals + keyword_signals + featured_signals
        if not signals:
            raise RuntimeError("Pinterest returned no usable shopping-category or keyword data: " + json.dumps(source_errors))

        qualified_count = 0
        for signal in signals:
            if upsert_opportunity(signal, run["id"]):
                qualified_count += 1

        db("agent_research_runs", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "summary": (
                f"Saved {len(category_signals)} Pinterest shopping-category signals, "
                f"{len(keyword_signals)} keyword trends, and {len(featured_signals)} featured-topic signals; "
                f"{qualified_count} passed the initial topic screen."
            ),
            "metrics": {
                "signals_collected": len(signals),
                "shopping_categories": len(category_signals),
                "keyword_trends": len(keyword_signals),
                "featured_topic_signals": len(featured_signals),
                "category_details": len(details),
                "raw_signals_saved": len(signals),
                "qualified_opportunities": qualified_count,
                "region": region,
                "category_metrics_requested": ["ENGAGEMENT", "OUTBOUND_CLICK", "SAVE"],
                "source_errors": source_errors,
                "source_skips": source_skips,
                "sources_attempted": sources_attempted,
            },
        }, f"id=eq.{run['id']}")
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {
                "run_id": run["id"],
                "signals_collected": len(signals),
                "shopping_categories": len(category_signals),
                "keyword_trends": len(keyword_signals),
                "featured_topic_signals": len(featured_signals),
                "source_errors": source_errors,
                "source_skips": source_skips,
            },
            "completed_at": now(),
            "error_message": None,
        }, f"id=eq.{task['id']}")
        log(task["id"], "pinterest_trends_scan_completed", {
            "run_id": run["id"], "signals": len(signals),
            "categories": len(category_signals), "keywords": len(keyword_signals),
            "featured_topics": len(featured_signals),
            "qualified": qualified_count, "source_errors": source_errors,
            "source_skips": source_skips,
        })
        print(f"[{now()}] Pinterest discovery complete: {len(category_signals)} shopping-category signals, {len(keyword_signals)} keywords, {len(featured_signals)} featured-topic signals")
    except Exception as exc:
        message = str(exc)[:1500]
        db("agent_research_runs", "PATCH", {
            "status": "failed", "completed_at": now(), "error_message": message
        }, f"id=eq.{run['id']}")
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": message, "completed_at": now()
        }, f"id=eq.{task['id']}")
        log(task["id"], "pinterest_trends_scan_failed", {"error": message})
        print(f"[{now()}] Pinterest discovery failed: {message}")



def ensure_board_setting(board_name: str) -> dict:
    """Create the registry row for a market board without overwriting owner settings."""
    clean_name = re.sub(r"\s+", " ", str(board_name or "")).strip()[:50]
    if not clean_name:
        raise ValueError("A board name is required to create its registry record.")
    existing = db(
        "agent_board_settings", "GET", None,
        "select=board_name,slug,description,daily_target,is_active&board_name=eq."
        + urllib.parse.quote(clean_name, safe="") + "&limit=1",
    )
    if existing:
        return existing[0]

    slug = re.sub(r"[^a-z0-9]+", "-", clean_name.casefold()).strip("-") or "jrc-finds"
    suffix = 1
    base_slug = slug
    while db(
        "agent_board_settings", "GET", None,
        "select=board_name&slug=eq." + urllib.parse.quote(slug, safe="") + "&limit=1",
    ):
        suffix += 1
        slug = f"{base_slug}-{suffix}"
    payload = {
        "board_name": clean_name,
        "slug": slug,
        "description": board_description(clean_name),
        "daily_target": 2,
        "is_active": True,
    }
    created = db("agent_board_settings", "POST", payload)
    if created:
        return created[0]
    rows = db(
        "agent_board_settings", "GET", None,
        "select=board_name,slug,description,daily_target,is_active&board_name=eq."
        + urllib.parse.quote(clean_name, safe="") + "&limit=1",
    )
    if not rows:
        raise RuntimeError(f"Could not register market board: {clean_name}")
    return rows[0]


def remaining_board_daily_pin_budget(board_name: str, daily_target: int) -> int:
    """Fill only the gap between today's published Pins and ready board inventory."""
    from zoneinfo import ZoneInfo
    local_now = datetime.now(ZoneInfo(os.getenv("JRC_TIMEZONE", "America/Denver")))
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    rows = db_all(
        "pinterest_pins",
        "select=id,status,published_at,manual_published_at&board_name=eq."
        + urllib.parse.quote(str(board_name), safe="")
        + "&pin_type=eq.informational&order=id.asc",
        max_rows=10000,
    )
    published_today = 0
    ready_inventory = 0
    ready_statuses = {"draft", "ready", "queued", "publishing", "publish_failed", "publish_unknown"}
    for row in rows:
        status = str(row.get("status") or "").casefold()
        if status in ready_statuses:
            ready_inventory += 1
            continue
        published_at = row.get("manual_published_at") if status == "manual_published" else row.get("published_at")
        if status in {"published", "manual_published"} and published_at:
            try:
                published = datetime.fromisoformat(str(published_at).replace("Z", "+00:00"))
                if published.astimezone(timezone.utc) >= day_start:
                    published_today += 1
            except (TypeError, ValueError):
                continue
    return max(0, int(daily_target) - published_today - ready_inventory)


def ensure_opportunity_guide(opportunity: dict) -> dict:
    """Create or reuse a published JRC buying guide for an approved market."""
    opportunity_id = str(opportunity.get("id") or "").strip()
    topic = str(opportunity.get("opportunity_title") or "").strip()
    if not opportunity_id or not topic:
        raise ValueError("A valid opportunity ID and title are required to create its JRC guide.")
    featured = guide_for(topic)
    if featured:
        rows = db("articles", "GET", None,
                  "select=id,slug,status&status=eq.published&slug=eq." + featured["slug"]) or []
        if rows:
            return rows[0]
    auto = os.getenv("JRC_AUTO_GUIDES", "1") != "0"
    encoded_id = urllib.parse.quote(opportunity_id, safe="")
    existing = db(
        "articles", "GET", None,
        "select=id,slug,status&opportunity_id=eq." + encoded_id
        + "&agent_generated=eq.true&order=created_at.asc&limit=1",
    ) or []
    if not auto and (not existing or existing[0].get("status") != "published"):
        return None
    if existing:
        guide = existing[0]
        if guide.get("status") != "published":
            updated = db(
                "articles", "PATCH",
                {"status": "published", "published_at": now()},
                "id=eq." + urllib.parse.quote(str(guide["id"]), safe=""),
            ) or []
            if updated:
                guide = updated[0]
        return guide
    article = build_opportunity_article_draft(topic, opportunity_id)
    article["published_at"] = now()
    created = db("articles", "POST", article) or []
    if not created or not created[0].get("id") or not created[0].get("slug"):
        raise RuntimeError("The JRC guide could not be created or its public URL was not returned.")
    return created[0]


def jrc_guide_url(slug: str) -> str:
    """Return the canonical public URL for a generated JRC guide."""
    base = (
        os.getenv("JRC_PUBLIC_SITE_URL")
        or os.getenv("VITE_PUBLIC_SITE_URL")
        or "https://jrc-pin-site.netlify.app"
    ).strip().rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("JRC_PUBLIC_SITE_URL must be an HTTPS URL.")
    return base + "/guides/" + urllib.parse.quote(str(slug or "").strip(), safe="-")


def process_topic_pin_drafts(task: dict) -> None:
    """Create save-first Pins linked to a JRC guide, with optional licensed photos."""
    try:
        options = task.get("input") or {}
        opportunity_id = str(options.get("opportunity_id") or "").strip()
        if not opportunity_id:
            raise ValueError("topic_pin_drafts task requires input.opportunity_id")
        rows = db(
            "agent_opportunities", "GET", None,
            "select=id,opportunity_title,niche,status,score,evidence&id=eq."
            + urllib.parse.quote(opportunity_id, safe="") + "&limit=1",
        )
        if not rows:
            raise ValueError(f"Opportunity not found: {opportunity_id}")
        opportunity = rows[0]
        if opportunity.get("status") != "approved":
            raise ValueError("The agent must select the topic before generating its Pins.")

        # A queued task may predate the product-family rotation rules. Recheck
        # the family budget here so stale queued sock/audience variants cannot
        # bypass the scheduler's new cap after a worker restart.
        family = normalize_market_family(
            str(opportunity.get("opportunity_title") or ""), str(opportunity.get("niche") or "")
        )
        if not family:
            result = {
                "opportunity_id": opportunity_id, "topic": opportunity["opportunity_title"],
                "pin_drafts_created": 0, "pin_drafts_present": 0,
                "skipped": True, "skip_reason": "unclassified_product_family",
                "product_family": None,
            }
            db("agent_tasks", "PATCH", {
                "status": "completed", "result": result, "completed_at": now(), "error_message": None,
            }, "id=eq." + urllib.parse.quote(str(task["id"]), safe=""))
            log(task["id"], "pinterest_topic_batch_skipped_unclassified_family", result)
            return
        if family:
            active_opportunities = db_all(
                "agent_opportunities",
                "select=id,opportunity_title,niche,score,score_explanation,last_seen_at&status=in.(discovered,approved)",
                max_rows=10000,
            )
            historical_opportunities = db_all(
                "agent_opportunities",
                "select=id,opportunity_title,niche,status",
                max_rows=10000,
            )
            # Keep the active query independent for scheduler compatibility,
            # while merging the complete history for lifetime family counts.
            all_opportunities_by_id = {
                str(row.get("id") or ""): row
                for row in historical_opportunities + active_opportunities
                if row.get("id")
            }
            all_opportunities = list(all_opportunities_by_id.values())
            family_opportunities = [
                row for row in all_opportunities
                if normalize_market_family(
                    str(row.get("opportunity_title") or ""), str(row.get("niche") or "")
                ) == family
            ]
            family_ids = {str(row.get("id") or "") for row in family_opportunities}
            family_query_ids = ",".join(
                urllib.parse.quote(value, safe="") for value in sorted(family_ids) if value
            )
            family_pins = db_all(
                "pinterest_pins",
                "select=id,opportunity_id,title,creative_angle&agent_generated=eq.true&opportunity_id=in.(" + family_query_ids + ")",
                max_rows=10000,
            ) if family_query_ids else []
            family_counts: dict[str, int] = {}
            for family_pin in family_pins:
                pin_topic_id = str(family_pin.get("opportunity_id") or "")
                if pin_topic_id:
                    family_counts[pin_topic_id] = family_counts.get(pin_topic_id, 0) + 1
            family_total = sum(family_counts.values())
            family_limit = topic_pin_limit()
            if family_total >= family_limit:
                result = {
                    "opportunity_id": opportunity_id, "topic": opportunity["opportunity_title"],
                    "pin_drafts_created": 0, "pin_drafts_present": 0,
                    "skipped": True, "skip_reason": "product_family_pin_limit_reached",
                    "product_family": family, "family_pin_count": family_total,
                    "family_pin_limit": family_limit,
                }
                db("agent_tasks", "PATCH", {
                    "status": "completed", "result": result, "completed_at": now(), "error_message": None,
                }, "id=eq." + urllib.parse.quote(str(task["id"]), safe=""))
                log(task["id"], "pinterest_topic_batch_skipped_family_limit", result)
                return
            family_pin_ids = ",".join(
                urllib.parse.quote(str(row.get("id") or ""), safe="")
                for row in family_pins if row.get("id")
            )
            lookback = (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat()
            family_analytics = db_all(
                "pinterest_pin_analytics",
                "select=pin_id,metrics,period_end&period_end=gte." + lookback
                + ("&pin_id=in.(" + family_pin_ids + ")" if family_pin_ids else ""),
                max_rows=10000,
            ) if family_pin_ids else []
            family_ranked = choose_active_topics(
                active_opportunities, family_pins, family_analytics,
                max_topics=500, family_pin_limit=family_limit,
                family_opportunities=all_opportunities,
            )
            family_owner = next((row for row in family_ranked
                                 if normalize_market_family(row.get("topic") or "", row.get("niche") or "") == family), None)
            if family_owner and family_owner.get("market_stage") == "fading":
                family_owner = None
            owner_id = family_owner.get("id") if family_owner else None
            if str(owner_id or "") != opportunity_id:
                result = {
                    "opportunity_id": opportunity_id, "topic": opportunity["opportunity_title"],
                    "pin_drafts_created": 0, "pin_drafts_present": 0,
                    "skipped": True,
                    "skip_reason": "another_topic_owns_product_family" if owner_id else "product_family_not_selected_for_production",
                    "product_family": family, "family_owner_opportunity_id": owner_id,
                    "family_pin_count": family_total, "family_pin_limit": family_limit,
                }
                db("agent_tasks", "PATCH", {
                    "status": "completed", "result": result, "completed_at": now(), "error_message": None,
                }, "id=eq." + urllib.parse.quote(str(task["id"]), safe=""))
                log(task["id"], "pinterest_topic_batch_skipped_family_owner", result)
                return

        production_date = str(options.get("production_date") or datetime.now(timezone.utc).date().isoformat())
        board_name = board_for_topic(
            " ".join((opportunity["opportunity_title"], opportunity.get("niche") or ""))
        )[:50]
        board_setting = ensure_board_setting(board_name)
        board_daily_target = max(0, min(10, int(board_setting.get("daily_target") or 0)))
        requested_value = options.get("daily_target")
        requested_target = max(0, min(10, int(requested_value if requested_value is not None else board_daily_target)))
        board_remaining = remaining_board_daily_pin_budget(board_name, board_daily_target)
        daily_target = min(
            requested_target,
            board_daily_target,
            board_remaining,
            remaining_informational_pin_budget(),
        )

        # Old unapproved drafts used generic Amazon search URLs. Convert only
        # untouched agent drafts; never rewrite ready, queued, or published Pins.
        legacy = db(
            "pinterest_pins", "GET", None,
            "select=id,title,creative_angle,image_url,status,pin_type&opportunity_id=eq."
            + urllib.parse.quote(opportunity_id, safe="")
            + "&agent_generated=eq.true&pin_type=eq.commercial&status=eq.draft",
        ) or []
        for row in legacy:
            db(
                "pinterest_pins", "PATCH",
                {"pin_type": "informational", "destination_url": None, "image_url": None,
                 "creative_angle": "Save-first market checklist — no product listing or affiliate destination"},
                "id=eq." + urllib.parse.quote(str(row["id"]), safe="")
                + "&status=eq.draft&pin_type=eq.commercial",
            )

        existing = db(
            "pinterest_pins", "GET", None,
            "select=id,title,creative_angle,image_url,status,pin_type&opportunity_id=eq."
            + urllib.parse.quote(opportunity_id, safe="")
            + "&agent_generated=eq.true&order=created_at.asc",
        ) or []
        topic_remaining = remaining_topic_pin_capacity(len(existing))
        daily_target = min(daily_target, topic_remaining)
        family_and_topic_pins = family_pins + existing
        known = {
            str(row.get("title") or "").strip().casefold()
            for row in family_and_topic_pins if str(row.get("title") or "").strip()
        }
        known_creative_angles = {
            str(row.get("creative_angle") or "").strip().casefold()
            for row in family_and_topic_pins if str(row.get("creative_angle") or "").strip()
        }
        feedback_rows = db(
            "agent_decision_feedback", "GET", None,
            "select=reason_category,reason_notes,opportunity_title_snapshot,niche_snapshot,created_at"
            + "&opportunity_id=eq." + urllib.parse.quote(opportunity_id, safe="")
            + "&decision=eq.rejected&order=created_at.desc&limit=30",
        ) or []
        feedback_categories = sorted({
            str(row.get("reason_category") or "").strip()
            for row in feedback_rows if str(row.get("reason_category") or "").strip()
        })
        related_searches = []
        for evidence_item in opportunity.get("evidence") or []:
            if not isinstance(evidence_item, dict):
                continue
            record_type = (evidence_item.get("metadata") or {}).get("record_type")
            if record_type in {"pinterest_category_related_search", "pinterest_featured_related_search"}:
                related = str(evidence_item.get("headline") or "").strip()
                if related and related.casefold() not in {value.casefold() for value in related_searches}:
                    related_searches.append(related)
        # Avoid generating multiple generic angles for one term while other
        # usable related searches remain unexplored.
        usable_related_count = len({
            value.casefold() for value in related_searches
            if is_usable_market_term(value)
        })
        if usable_related_count:
            daily_target = min(daily_target, usable_related_count + 1)
        drafts = [
            draft for draft in build_daily_topic_pin_drafts(
                opportunity["opportunity_title"],
                related_searches=related_searches,
                max_drafts=daily_target,
                production_date=production_date,
                exclude_titles=known,
                feedback=feedback_rows,
                exclude_creative_angles=known_creative_angles,
            )
            if str(draft.get("title") or "").strip().casefold() not in known
        ][:daily_target]

        guide = ensure_opportunity_guide(opportunity) if (drafts or existing) else None
        guide_url = jrc_guide_url(guide["slug"]) if guide else ""

        # Attach older untouched drafts to the generated guide without
        # overwriting any destination an administrator has already set.
        if guide:
            for old_pin in existing:
                if old_pin.get("status") == "draft" and not old_pin.get("destination_url"):
                    db(
                        "pinterest_pins", "PATCH",
                        {"article_id": guide["id"], "destination_url": guide_url},
                        "id=eq." + urllib.parse.quote(str(old_pin["id"]), safe="")
                        + "&status=eq.draft&destination_url=is.null",
                    )

        missing = []
        for draft in drafts:
            draft["opportunity_id"] = opportunity_id
            draft["article_id"] = guide["id"] if guide else None
            draft["board_name"] = board_name
            draft["destination_url"] = guide_url or None
            draft["image_url"] = None
            draft["pin_type"] = "informational"
            draft["agent_generated"] = True
            missing.append(draft)

        created_rows = db("pinterest_pins", "POST", missing) if missing else []
        created = [
            {**draft, **(created_rows[index] if index < len(created_rows or []) else {})}
            for index, draft in enumerate(missing)
        ]
        if any(not pin.get("id") for pin in created):
            raise RuntimeError("Pinterest Pin drafts were created, but their IDs were not returned; graphics were not rendered.")

        # Topic Pins use the same photo-required render task as candidate Pins.
        # This keeps one enforcement point and gives missing-photo failures the
        # existing bounded retry path instead of silently falling back to art.
        unrendered = db(
            "pinterest_pins", "GET", None,
            "select=id&opportunity_id=eq." + urllib.parse.quote(opportunity_id, safe="")
            + "&agent_generated=eq.true&status=eq.draft&image_url=is.null&limit=100",
        ) or []
        render_task_queued = False
        if unrendered:
            pending_render = db(
                "agent_tasks", "GET", None,
                "select=id&task_type=eq.pin_render&status=in.(pending,in_progress)"
                "&input->>opportunity_id=eq." + urllib.parse.quote(opportunity_id, safe="")
                + "&limit=1",
            ) or []
            if not pending_render:
                db("agent_tasks", "POST", {
                    "task_type": "pin_render",
                    "status": "pending",
                    "input": {
                        "opportunity_id": opportunity_id,
                        "requested_from": "topic_pin_drafts",
                    },
                })
                render_task_queued = True
        graphics_rendered = 0

        result = {
            "opportunity_id": opportunity_id,
            "topic": opportunity["opportunity_title"],
            "production_date": production_date,
            "daily_target": daily_target,
            "topic_pin_limit": topic_pin_limit(),
            "topic_pin_count_before_batch": len(existing),
            "topic_pin_capacity_remaining_before_batch": topic_remaining,
            "copy_source": "market-specific informational/save-first copy",
            "pin_drafts_created": len(created),
            "pin_drafts_present": len(existing) + len(created),
            "graphics_rendered": graphics_rendered,
            "graphics_queued": render_task_queued,
            "unrendered_pin_count": len(unrendered),
            "rejection_feedback_count": len(feedback_rows),
            "rejection_feedback_categories": feedback_categories,
            "feedback_applied": bool(feedback_rows),
            "guide_id": guide.get("id") if guide else None,
            "guide_url": guide_url or None,
            "destination_policy": "Generated market Pins link to their automatically published JRC buying guide. No retailer or affiliate links are added before authorization.",
        }
        db("agent_tasks", "PATCH", {
            "status": "completed", "result": result, "completed_at": now(), "error_message": None,
        }, "id=eq." + urllib.parse.quote(str(task["id"]), safe=""))
        log(task["id"], "pinterest_topic_pin_drafts_created", result)
        print(f"[{now()}] Created {len(created)} guide-linked informational Pins for {opportunity['opportunity_title']} (target={daily_target})")
    except Exception as exc:
        message = str(exc)[:1200]
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": message, "completed_at": now(),
        }, "id=eq." + urllib.parse.quote(str(task["id"]), safe=""))
        log(task["id"], "pinterest_topic_pin_drafts_failed", {"error": message})
        print(f"[{now()}] Pinterest topic Pin drafting failed: {message}")


def topic_pin_limit() -> int:
    """Return the per-topic lifetime Pin cap (25 by default, hard ceiling 100)."""
    try:
        configured_limit = int(os.getenv("JRC_TOPIC_PIN_LIMIT", "25"))
    except (TypeError, ValueError):
        configured_limit = 25
    return max(0, min(100, configured_limit))


def remaining_topic_pin_capacity(existing_count: int) -> int:
    """Return how many more generated Pins a topic may receive."""
    try:
        count = max(0, int(existing_count))
    except (TypeError, ValueError):
        count = 0
    return max(0, topic_pin_limit() - count)


def _daily_pin_created_count(pin_type: str) -> int:
    """Count all agent-generated Pins of a type created since local midnight."""
    from zoneinfo import ZoneInfo

    local_now = datetime.now(ZoneInfo(os.getenv("JRC_TIMEZONE", "America/Denver")))
    day_start_utc = local_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    rows = db(
        "pinterest_pins", "GET", None,
        "select=id&agent_generated=eq.true&pin_type=eq."
        + urllib.parse.quote(pin_type, safe="")
        + "&created_at=gte." + urllib.parse.quote(day_start_utc, safe="") + "&limit=5000",
    ) or []
    return len(rows)


def remaining_daily_commercial_pin_budget() -> int:
    """Return the remaining account-wide commercial Pin budget for the local day.

    Rejected Pins still count so rejection cannot trigger endless replacement drafts.
    """
    try:
        configured_limit = int(os.getenv("JRC_DAILY_COMMERCIAL_PIN_LIMIT", "5"))
    except (TypeError, ValueError):
        configured_limit = 5
    return max(0, min(5, configured_limit) - _daily_pin_created_count("commercial"))


def remaining_informational_pin_budget() -> int:
    """Return the remaining daily allowance for useful, linkless save-first Pins.

    The default is intentionally large enough to serve multiple independent
    boards. Operators can lower it for resource control; the hard safety ceiling
    prevents a bad environment value from creating an unbounded daily batch.
    """
    try:
        configured_limit = int(os.getenv("INFO_PIN_DAILY_LIMIT", "40"))
    except (TypeError, ValueError):
        configured_limit = 40
    return max(0, min(100, configured_limit) - _daily_pin_created_count("informational"))



def create_pin_drafts_for_candidate(candidate_id: str, title: str, opportunity_id: str | None) -> dict:
    """Create save-first Pins; commercial Pins require a verified listing and authorized affiliate destination."""
    candidate_filter = urllib.parse.quote(str(candidate_id), safe="")
    candidate_rows = db(
        "agent_product_candidates", "GET", None,
        "select=id,amazon_url,asin,listing_verified_at,status,product_title,affiliate_url,affiliate_link_verified_at,affiliate_status&id=eq." + candidate_filter + "&limit=1",
    )
    candidate = candidate_rows[0] if candidate_rows else {}
    product_url = verified_amazon_product_url(candidate)
    affiliate_url = verified_amazon_affiliate_url(candidate)
    listing_verified = bool(product_url)
    affiliate_program_approved = os.getenv("JRC_AMAZON_ASSOCIATES_APPROVED", "false").strip().lower() in ("1", "true", "yes", "on")
    affiliate_integration_enabled = os.getenv("JRC_AFFILIATE_INTEGRATION_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")
    commercial_enabled = bool(affiliate_program_approved and affiliate_integration_enabled and listing_verified and affiliate_url)

    existing = db("pinterest_pins", "GET", None,
        "select=id,title,image_url,destination_url,pin_type,board_name,status,creative_angle&product_candidate_id=eq." + candidate_filter
        + "&agent_generated=eq.true&order=created_at.asc") or []

    # Repair legacy commercial drafts until the final affiliate integration is authorized.
    # Only untouched drafts are eligible: never rewrite a queued, approved,
    # published, or manually published Pin.
    repaired_legacy = 0
    if not commercial_enabled:
        for row in existing:
            if row.get("pin_type") == "commercial" and row.get("status") == "draft":
                repaired = db("pinterest_pins", "PATCH", {
                    "pin_type": "informational",
                    "destination_url": None,
                    "image_url": None,
                    "creative_angle": "Informational checklist — product listing or affiliate destination not yet authorized",
                }, "id=eq." + str(row["id"]) + "&status=eq.draft&pin_type=eq.commercial")
                if repaired:
                    row["pin_type"] = "informational"
                    row["destination_url"] = None
                    row["image_url"] = None
                    row["creative_angle"] = "Informational checklist — product listing or affiliate destination not yet authorized"
                    repaired_legacy += 1

    pin_limit = os.getenv("PIN_DRAFTS_PER_CANDIDATE", "5")
    commercial_expected = (
        build_pin_drafts(candidate.get("product_title") or title, max_drafts=pin_limit)
        if commercial_enabled else []
    )
    known_titles = {
        str(row.get("title") or "").strip().casefold()
        for row in existing if str(row.get("title") or "").strip()
    }
    missing_commercial = [
        row for row in commercial_expected
        if row["title"].strip().casefold() not in known_titles
    ]
    try:
        configured_info_limit = int(os.getenv("INFO_PIN_DRAFTS_PER_CANDIDATE", "2"))
    except (TypeError, ValueError):
        configured_info_limit = 2
    configured_info_limit = max(0, min(5, configured_info_limit))
    # Candidate and topic generation share the same account-wide daily limits.
    commercial_budget = remaining_daily_commercial_pin_budget()
    missing_commercial = missing_commercial[:commercial_budget]
    info_budget = remaining_informational_pin_budget()
    expected_informational = build_informational_pin_drafts(
        title, max_drafts=min(configured_info_limit, info_budget)
    )
    expected = missing_commercial + expected_informational
    missing = [row for row in expected if row["title"].strip().casefold() not in known_titles]

    # Product verification alone is not affiliate authorization. Never create a
    # commercial Pin until the final-stage Associates destination is verified.
    created = []
    if missing:
        for row in missing:
            row["product_candidate_id"] = candidate_id
            row["opportunity_id"] = opportunity_id
            row["agent_generated"] = True
            row["board_name"] = row.get("board_name") or board_for_topic(
                " ".join((title, row.get("title", ""), row.get("description", ""),
                          " ".join(row.get("keywords") or [])))
            )
            if row.get("pin_type") == "commercial":
                row["destination_url"] = affiliate_url
        created = db("pinterest_pins", "POST", missing) or []
        existing.extend(created)

    for row in existing:
        if not row.get("board_name"):
            board_name = board_for_topic(
                " ".join((title, row.get("title", ""), row.get("description", ""),
                          " ".join(row.get("keywords") or [])))
            )
            db("pinterest_pins", "PATCH", {"board_name": board_name},
               "id=eq." + str(row["id"]) + "&board_name=is.null")
            row["board_name"] = board_name

    unrendered = [row for row in existing if not row.get("image_url")]
    render_task_queued = False
    render_enabled = os.getenv("JRC_PIN_RENDER_ENABLED", "true").strip().lower() in ("1", "true", "yes", "on")
    if unrendered and render_enabled:
        pending = db("agent_tasks", "GET", None,
            "select=id&task_type=eq.pin_render&status=in.(pending,in_progress)&input->>candidate_id=eq." + candidate_filter + "&limit=1")
        if not pending:
            db("agent_tasks", "POST", {
                "task_type": "pin_render", "status": "pending",
                "input": {"candidate_id": candidate_id, "requested_from": "automatic_content_pipeline"},
            })
            render_task_queued = True
    return {
        "created": len(created),
        "present": len(existing),
        "commercial_ready": sum(1 for row in existing if row.get("pin_type") == "commercial"
                                and commercial_enabled and row.get("destination_url") == affiliate_url),
        "commercial_blocked": not commercial_enabled,
        "listing_verified": listing_verified,
        "affiliate_integration_ready": bool(affiliate_program_approved and affiliate_integration_enabled and affiliate_url),
        "legacy_commercial_repaired": repaired_legacy,
        "unrendered": len(unrendered),
        "render_task_queued": render_task_queued,
    }

def process_product_scout(task: dict) -> None:
    """Create a product research candidate and automatically prepare save-first Pins."""
    try:
        options = task.get("input") or {}
        opportunity_id = options.get("opportunity_id")
        research_item_id = options.get("research_item_id")
        if bool(opportunity_id) == bool(research_item_id):
            raise ValueError("product_scout task requires exactly one of opportunity_id or research_item_id")

        candidate_payload = {
            "marketplace": "amazon.com",
            "status": "needs_listing_review",
        }
        if opportunity_id:
            rows = db(
                "agent_opportunities", "GET", None,
                f"select=id,niche,opportunity_title,score&id=eq.{urllib.parse.quote(str(opportunity_id), safe='')}&limit=1",
            )
            if not rows:
                raise ValueError(f"Opportunity not found: {opportunity_id}")
            opportunity = rows[0]
            title = opportunity["opportunity_title"]
            search_query = title
            source_rows = db(
                "agent_research_items", "GET", None,
                "select=id,source_name,source_url,headline,summary,observed_at,metadata"
                "&opportunity_id=eq." + urllib.parse.quote(str(opportunity["id"]), safe="")
                + "&order=observed_at.desc&limit=1",
            )
            source_signal = source_rows[0] if source_rows else None
            candidate_payload.update({
                "opportunity_id": opportunity["id"],
                "product_title": title,
                **opportunity_source_fields(opportunity, source_signal),
            })
        else:
            signals = db(
                "agent_research_items", "GET", None,
                f"select=id,headline,summary,source_name,source_url,metadata&id=eq.{urllib.parse.quote(str(research_item_id), safe='')}&limit=1",
            )
            if not signals:
                raise ValueError(f"Research signal not found: {research_item_id}")
            signal = signals[0]
            title = signal["headline"]
            metadata = signal.get("metadata") or {}
            category = metadata.get("category") or "Unclassified"
            search_query = " ".join(part for part in [title, category if category != "Unclassified" else ""] if part)
            candidate_payload.update({
                "research_item_id": signal["id"],
                "product_title": title,
                "research_notes": (
                    f"Exploratory lead from {signal.get('source_name') or 'a research signal'}. "
                    f"Category: {category}. Source: {signal.get('source_url') or 'not supplied'}. "
                    f"Signal summary: {signal.get('summary') or 'No summary supplied'}. "
                    "This is not a qualified opportunity. Investigate specific products, "
                    "buyer demand, competition, pricing, and an eligible affiliate route before proceeding."
                ),
            })

        search = "https://www.amazon.com/s?" + urllib.parse.urlencode({"k": search_query})
        candidate_payload["amazon_search_url"] = search
        existing_query = (
            "select=id&opportunity_id=eq." + urllib.parse.quote(str(opportunity_id), safe="") + "&limit=1"
        ) if opportunity_id else (
            "select=id&research_item_id=eq." + urllib.parse.quote(str(research_item_id), safe="") + "&limit=1"
        )
        existing_candidate = db("agent_product_candidates", "GET", None, existing_query.replace("select=id", "select=id,status"))
        if existing_candidate:
            candidate_id = existing_candidate[0]["id"]
            candidate_status = existing_candidate[0].get("status") or "needs_listing_review"
        else:
            created = db("agent_product_candidates", "POST", candidate_payload)
            candidate_id = created[0]["id"]
            candidate_status = candidate_payload["status"]
        # Marketplace product discovery is intentionally disabled in the Pinterest-first phase.
        # Pinterest shopping trends identify categories and demand signals; they do not verify retailer listings.
        discovery_count = 0
        discovery_error = "Marketplace product discovery is deferred until JRC is approved for Amazon Associates."

        pin_state = create_pin_drafts_for_candidate(candidate_id, title, opportunity_id)
        if pin_state["commercial_ready"] and candidate_status == "needs_listing_review":
            db("agent_product_candidates", "PATCH", {"status": "pin_drafts_created"}, "id=eq." + str(candidate_id))
        elif not pin_state["listing_verified"] and candidate_status == "pin_drafts_created":
            db("agent_product_candidates", "PATCH", {"status": "needs_listing_review"}, "id=eq." + str(candidate_id))
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {
                "candidate_id": candidate_id,
                "amazon_search_url": search,
                "product_discoveries_saved": discovery_count,
                "product_discovery_provider": None,
                "product_discovery_error": discovery_error,
                "product_discovery_is_listing_verification": False,
                "phase": "pinterest_first",
                "pin_drafts_created": pin_state["created"],
                "pin_drafts_present": pin_state["present"],
                "commercial_drafts_ready": pin_state["commercial_ready"],
                "commercial_drafts_blocked_pending_listing_verification": not pin_state["listing_verified"],
                "commercial_drafts_blocked_pending_affiliate_integration": (
                    pin_state["listing_verified"] and not pin_state["affiliate_integration_ready"]
                ),
                "pin_graphics_pending": pin_state["unrendered"],
                "graphics_queued": pin_state["render_task_queued"],
                "listing_verification_required_for_product_claims": True,
                "affiliate_destination_added": bool(pin_state["commercial_ready"]),
                "source_type": "opportunity" if opportunity_id else "raw_research_signal",
            },
            "completed_at": now(),
        }, "id=eq." + str(task["id"]))
        log(task["id"], "automatic_content_batch_created", {
            "candidate_id": candidate_id,
            "opportunity_id": opportunity_id,
            "research_item_id": research_item_id,
            "pin_drafts_created": pin_state["created"],
            "pin_drafts_present": pin_state["present"],
            "pin_graphics_pending": pin_state["unrendered"],
        })
        print(f"[{now()}] Product topic processed: {title}; {pin_state['present']} Pin drafts present, {pin_state['unrendered']} graphics pending")
    except Exception as exc:
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": str(exc)[:1500], "completed_at": now()
        }, f"id=eq.{task['id']}")
        log(task["id"], "product_scout_failed", {"error": str(exc)[:1500]})
        print(f"[{now()}] Product scout failed: {exc}")

def fetch_authorized_product_image(image_url: str):
    """Fetch an HTTPS product image only from explicitly approved hostnames."""
    from PIL import Image

    parsed = urllib.parse.urlparse(image_url or "")
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Product image must be an HTTPS URL from an approved source")
    allowed = {host.strip().lower() for host in os.getenv("ALLOWED_PRODUCT_IMAGE_HOSTS", "").split(",") if host.strip()}
    hostname = parsed.hostname.lower()
    if not allowed or hostname not in allowed:
        raise ValueError(f"Image host {hostname!r} is not approved. Set ALLOWED_PRODUCT_IMAGE_HOSTS to the exact authorized image host after checking its reuse terms.")
    request = urllib.request.Request(image_url, headers={"User-Agent": "JRC-Finds/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Product image exceeds the 8 MB safety limit")
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image.thumbnail((780, 820))
    return image


def render_pin_png(title: str, angle: str, variant: int, photo_bytes: bytes = b"") -> bytes:
    """Render original market-specific Pin artwork; product photos are a separate final-stage asset."""
    from pin_graphics import render_pin_png as render_premium_pin
    return render_premium_pin(title, angle, variant, photo_bytes)


def upload_pin_asset(candidate_id: str, pin: dict, variant: int, *, allow_photo: bool = False, require_photo: bool = False, photo_query: str = "") -> str:
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not key:
        raise RuntimeError("Missing SUPABASE_SECRET_KEY (or legacy SUPABASE_SERVICE_ROLE_KEY)")
    encoded_id = urllib.parse.quote(str(candidate_id), safe="")
    topic_rows = db("agent_product_candidates", "GET", None,
        "select=product_title&id=eq." + encoded_id + "&limit=1")
    if topic_rows:
        topic_name = topic_rows[0].get("product_title") or ""
    else:
        opportunity_rows = db("agent_opportunities", "GET", None,
            "select=opportunity_title&id=eq." + encoded_id + "&limit=1")
        topic_name = (opportunity_rows[0].get("opportunity_title") if opportunity_rows else None) or ""
    # Prefer licensed, topic-relevant photos when available. Original JRC
    # artwork is the approved fallback and does not depend on photo availability.
    photo_query = photo_query or topic_name or pin.get("title") or ""
    photo = None
    if allow_photo:
        used_photo_urls = []
        used_media = db(
            "media_assets", "GET", None,
            "select=alt_text&bucket=eq.jrc-pins&storage_path=like."
            + urllib.parse.quote(f"{candidate_id}/%", safe="/%") + "&limit=1000",
        ) or []
        for media in used_media:
            alt_text = str(media.get("alt_text") or "")
            if alt_text.startswith("Photo:") and "; source " in alt_text:
                source_and_image = alt_text.split("; source ", 1)[1]
                source_url, _, image_part = source_and_image.partition("; image ")
                if source_url.strip():
                    used_photo_urls.append(source_url.strip())
                if image_part.strip():
                    used_photo_urls.append(image_part.strip())
        try:
            photo = find_pixabay_photo(photo_query, used_photo_urls)
        except Exception as exc:
            print(f"[{now()}] Pixabay lookup unavailable for {photo_query!r}: {exc}")
        try:
            photo = photo or find_openverse_photo(
                photo_query, variant=variant, exclude_urls=used_photo_urls
            )
        except Exception as exc:
            print(f"[{now()}] Optional photo lookup unavailable for {photo_query!r}: {exc}")
            if require_photo:
                raise
    if require_photo and not photo:
        raise OpenverseImageError(f"No suitable licensed photo found for {photo_query!r}; photo-only mode is enabled.")
    photo_bytes = (photo or {}).get("content") or b""
    content = render_pin_png(pin["title"], pin.get("creative_angle") or "Product guide", variant, photo_bytes)
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(pin["id"]))
    path = f"{candidate_id}/{safe_id}.png"
    url = f"{base}/storage/v1/object/jrc-pins/{path}"
    storage_headers = {
        "apikey": key,
        "Content-Type": "image/png",
        "x-upsert": "true",
    }
    if not key.startswith("sb_secret_"):
        storage_headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, data=content, headers=storage_headers, method="POST")
    with urllib.request.urlopen(req, timeout=40) as response:
        response.read()
    public_url = f"{base}/storage/v1/object/public/jrc-pins/{path}"
    media_query = (
        "select=id&bucket=eq.jrc-pins&storage_path=eq."
        + urllib.parse.quote(path, safe="") + "&limit=1"
    )
    existing_media = db("media_assets", "GET", None, media_query)
    media_payload = {
        "bucket": "jrc-pins",
        "storage_path": path,
        "public_url": public_url,
        "alt_text": (
            f"Photo: {photo['title']} by {photo['creator']} ({photo['license']}; "
            f"{photo['license_url']}); source {photo['source_url']}; image {photo['image_url']}"
            if photo else f"JRC Finds original Pin artwork v3: original topic illustration for {pin.get('title') or topic_name}"
        ),
        "mime_type": "image/png",
        "file_size": len(content),
    }
    if existing_media:
        db("media_assets", "PATCH", media_payload, f"id=eq.{existing_media[0]['id']}")
    else:
        db("media_assets", "POST", media_payload)
    return public_url


def process_pin_render(task: dict) -> None:
    """Render missing draft Pin graphics for a candidate or opportunity owner."""
    try:
        options = task.get("input") or {}
        candidate_id = str(options.get("candidate_id") or "").strip()
        opportunity_id = str(options.get("opportunity_id") or "").strip()
        if bool(candidate_id) == bool(opportunity_id):
            raise ValueError("pin_render task requires exactly one of candidate_id or opportunity_id")

        if candidate_id:
            owner_id = candidate_id
            owner_field = "product_candidate_id"
            rows = db(
                "agent_product_candidates", "GET", None,
                "select=id,product_title&id=eq."
                + urllib.parse.quote(candidate_id, safe="") + "&limit=1",
            )
            if not rows:
                raise ValueError(f"Product candidate not found: {candidate_id}")
            owner_title = rows[0].get("product_title") or "candidate"
        else:
            owner_id = opportunity_id
            owner_field = "opportunity_id"
            rows = db(
                "agent_opportunities", "GET", None,
                "select=id,opportunity_title&id=eq."
                + urllib.parse.quote(opportunity_id, safe="") + "&limit=1",
            )
            if not rows:
                raise ValueError(f"Opportunity not found: {opportunity_id}")
            owner_title = rows[0].get("opportunity_title") or "topic"

        # Only agent-generated drafts are eligible. Premium refreshes are limited
        # to informational Pins; ordinary render tasks fill missing images only.
        # Licensed photos are optional: original JRC artwork is the supported fallback.
        pin_filter = (
            f"select=id,title,creative_angle,image_url&{owner_field}=eq."
            + urllib.parse.quote(owner_id, safe="")
            + "&agent_generated=eq.true&status=eq.draft&order=created_at.asc"
        )
        if options.get("regenerate_existing"):
            pin_filter += "&pin_type=eq.informational"
        all_owner_pins = db("pinterest_pins", "GET", None, pin_filter) or []
        if options.get("regenerate_existing"):
            pins = all_owner_pins
            variant_offset = 0
        else:
            # Continue after already-rendered images so a retry never reuses
            # variant zero for the next still-empty draft.
            variant_offset = sum(1 for row in all_owner_pins if row.get("image_url"))
            pins = [row for row in all_owner_pins if not row.get("image_url")]
        rendered = 0
        for index, pin in enumerate(pins):
            public_url = upload_pin_asset(
                owner_id, pin, variant_offset + index,
                allow_photo=True, require_photo=False,
            )
            updated = db(
                "pinterest_pins", "PATCH", {"image_url": public_url},
                "id=eq." + urllib.parse.quote(str(pin["id"]), safe="")
                + "&status=eq.draft&image_url=is.null",
            )
            if updated:
                rendered += 1
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {
                owner_field: owner_id,
                "graphics_rendered": rendered,
                "retry_count": options.get("retry_count", 0),
            },
            "error_message": None,
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "pin_graphics_rendered", {
            owner_field: owner_id, "graphics_rendered": rendered,
        })
        print(f"[{now()}] Rendered {rendered} Pin graphics for {owner_title}")
    except Exception as exc:
        error_message = str(exc)[:1500]
        retry_status, retry_input = next_render_attempt(task.get("input") or {})
        db("agent_tasks", "PATCH", {
            "status": retry_status,
            "input": retry_input,
            "error_message": error_message,
            "started_at": None,
            "completed_at": now() if retry_status == "failed" else None,
        }, f"id=eq.{task['id']}")
        log(task["id"], "pin_render_retry_queued" if retry_status == "pending" else "pin_render_failed", {
            "error": error_message,
            "retry_count": retry_input.get("retry_count", 0),
        })
        print(f"[{now()}] Pin rendering {retry_status}: {exc}")


def process_pin_publish(task: dict) -> None:
    """Publish one explicitly approved Pin to its matching public Pinterest board."""
    pin_id = (task.get("input") or {}).get("pin_id")
    pin = None
    pin_create_succeeded = False
    try:
        if not pin_id:
            raise ValueError("pin_publish task requires input.pin_id")
        rows = db(
            "pinterest_pins", "GET", None,
            "select=id,title,description,image_url,destination_url,board_name,status,article_id,pinterest_pin_id,pinterest_url,pin_type,product_candidate_id"
            + "&id=eq." + urllib.parse.quote(str(pin_id), safe="") + "&limit=1",
        )
        if not rows:
            raise ValueError(f"Approved Pin not found: {pin_id}")
        pin = rows[0]
        if pin.get("status") == "published" and pin.get("pinterest_pin_id"):
            db("agent_tasks", "PATCH", {
                "status": "completed", "completed_at": now(),
                "result": {"pin_id": pin_id, "pinterest_pin_id": pin["pinterest_pin_id"], "already_published": True},
            }, f"id=eq.{task['id']}")
            return
        if pin.get("status") != "queued":
            raise ValueError(f"Pin status is {pin.get('status')!r}; only queued Pins may publish.")
        access_tier = os.getenv("PINTEREST_ACCESS_TIER", "trial").strip().casefold() or "trial"
        if access_tier not in {"trial", "standard"}:
            raise ValueError("PINTEREST_ACCESS_TIER must be 'trial' or 'standard'.")
        token = get_pinterest_access_token()
        title = str(pin.get("title") or "").strip()
        description = str(pin.get("description") or "").strip()
        image_url = str(pin.get("image_url") or "").strip()
        destination_url = str(pin.get("destination_url") or "").strip()
        board_name = str(pin.get("board_name") or board_for_topic(title)).strip()
        if not title or len(title) > 100:
            raise ValueError("Pin title must contain 1–100 characters.")
        if len(description) > 800:
            raise ValueError("Pin description must be 800 characters or fewer.")
        informational_pin = str(pin.get("pin_type") or "commercial").strip().casefold() == "informational"
        if not image_url.startswith("https://"):
            raise ValueError("Pin image must use HTTPS.")
        if destination_url and not destination_url.startswith("https://"):
            raise ValueError("Pin destination must use HTTPS when supplied.")
        if not informational_pin and not destination_url:
            raise ValueError("Commercial Pins require an HTTPS destination URL.")

        # A commercial Amazon destination must still match a currently verified
        # candidate at publish time. Approval alone must not bypass a revoked or
        # stale listing verification.
        destination_host = urllib.parse.urlparse(destination_url).hostname
        amazon_destination = is_amazon_host(destination_host)
        candidate_id = pin.get("product_candidate_id")
        if not informational_pin and (amazon_destination or candidate_id):
            if not candidate_id:
                raise ValueError("Amazon commercial Pins must be linked to a verified product candidate.")
            candidate_rows = db(
                "agent_product_candidates", "GET", None,
                "select=asin,amazon_url,listing_verified_at,status&id=eq."
                + urllib.parse.quote(str(candidate_id), safe="") + "&limit=1",
            )
            verified_url = verified_amazon_product_url(candidate_rows[0] if candidate_rows else {})
            if not verified_url or verified_url != destination_url:
                raise ValueError("Commercial Pin blocked: its destination no longer matches a currently verified product listing.")

        claimed_pin = db("pinterest_pins", "PATCH", {
            "status": "publishing",
            "board_name": board_name,
            "publish_attempted_at": now(),
            "publish_environment": os.getenv("PINTEREST_ENVIRONMENT", "production").strip().casefold(),
            "publish_access_tier": access_tier,
            "publish_error": None,
        }, f"id=eq.{pin_id}&status=eq.queued")
        if not claimed_pin:
            raise ValueError("Pin could not be claimed for publishing; refresh the dashboard before retrying.")

        board = find_or_create_board(
            access_token=token,
            board_name=board_name,
            description=board_description(board_name),
        )
        board_id = str(board.get("id") or "")
        if not board_id:
            raise PinterestPublishError("Pinterest board lookup/create returned no board ID.", outcome_unknown=True)
        saved_board = db("pinterest_pins", "PATCH", {
            "pinterest_board_id": board_id,
            "board_name": board_name,
        }, f"id=eq.{pin_id}&status=eq.publishing")
        if not saved_board:
            raise RuntimeError("Could not save the matched Pinterest board ID; no Pin creation request was sent.")

        created = create_image_pin(
            access_token=token,
            board_id=board_id,
            title=title,
            description=description,
            image_url=image_url,
            link=destination_url,
        )
        pin_create_succeeded = True
        pinterest_pin_id = str(created["id"])
        pinterest_url = f"https://www.pinterest.com/pin/{pinterest_pin_id}/"
        saved_pin = db("pinterest_pins", "PATCH", {
            "status": "published",
            "pinterest_pin_id": pinterest_pin_id,
            "pinterest_url": pinterest_url,
            "pinterest_board_id": board_id,
            "published_at": now(),
            "publish_environment": os.getenv("PINTEREST_ENVIRONMENT", "production").strip().casefold(),
            "publish_access_tier": access_tier,
            "publish_error": None,
        }, f"id=eq.{pin_id}&status=eq.publishing")
        if not saved_pin:
            raise PinterestPublishError(
                "Pinterest created the Pin, but JRC could not save its confirmation. Check Pinterest before retrying.",
                outcome_unknown=True,
            )
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "result": {
                "pin_id": pin_id,
                "pinterest_pin_id": pinterest_pin_id,
                "pinterest_url": pinterest_url,
                "pinterest_board_id": board_id,
                "board_name": board_name,
                "publish_environment": os.getenv("PINTEREST_ENVIRONMENT", "production").strip().casefold(),
                "publish_access_tier": access_tier,
            },
            "error_message": None,
        }, f"id=eq.{task['id']}")
        log(task["id"], "pinterest_pin_published", {
            "pin_id": pin_id, "pinterest_pin_id": pinterest_pin_id,
            "board_name": board_name, "pinterest_board_id": board_id,
        })
        print(f"[{now()}] Published Pin {pinterest_pin_id} to board {board_name}")
    except Exception as exc:
        outcome_unknown = bool(getattr(exc, "outcome_unknown", False) or pin_create_succeeded)
        error_message = str(exc)[:1200]
        if pin is not None:
            status = "publish_unknown" if outcome_unknown else "publish_failed"
            db("pinterest_pins", "PATCH", {
                "status": status,
                "publish_error": error_message,
            }, f"id=eq.{pin_id}&status=in.(queued,publishing)")
        db("agent_tasks", "PATCH", {
            "status": "failed",
            "error_message": error_message + (" Remote outcome unknown; do not retry until checked in Pinterest." if outcome_unknown else ""),
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "pinterest_pin_publish_unknown" if outcome_unknown else "pinterest_pin_publish_failed", {
            "pin_id": pin_id, "error": error_message,
        })
        print(f"[{now()}] Pinterest publishing {'outcome unknown' if outcome_unknown else 'failed'}: {error_message}")




def get_pinterest_analytics_access_token() -> str:
    """Use a read-only app token for owned-Pin analytics, or an authorized user token."""
    token = os.getenv("PINTEREST_ANALYTICS_ACCESS_TOKEN", "").strip()
    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip()
    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip()
    expires_raw = os.getenv("PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT", "").strip()
    try:
        expires_at = float(expires_raw) if expires_raw else 0
    except ValueError:
        expires_at = 0

    if client_id and client_secret and (
        not token or not expires_at or expires_at <= time.time() + 300
    ):
        try:
            refreshed = request_trends_token(
                client_id=client_id,
                client_secret=client_secret,
                scopes="boards:read,pins:read",
            )
        except PinterestTrendsAuthError:
            user_token = get_optional_user_pinterest_token()
            if not user_token:
                raise
            return user_token
        values = {
            "PINTEREST_ANALYTICS_ACCESS_TOKEN": str(refreshed["access_token"]),
            "PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT": str(refreshed["access_token_expires_at"]),
            "PINTEREST_ANALYTICS_GRANTED_SCOPES": str(refreshed.get("scope") or ""),
        }
        persist_local_env(values)
        token = str(refreshed["access_token"])

    if not token:
        token = get_optional_user_pinterest_token()
    if not token:
        raise PinterestPublishError("Pinterest analytics requires an authorized access token.")
    return token


def fetch_pinterest_pin_analytics(url: str, token: str) -> dict:
    """Fetch Pin metrics, refreshing the app token once if Pinterest rejects it."""
    def request(access_token: str):
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + access_token,
            "Accept": "application/json",
            "User-Agent": "JRC-Market-Hunter/0.1",
        })
        with urllib.request.urlopen(req, timeout=25) as response:
            return json.loads(response.read() or b"{}")

    try:
        return request(token)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
        # A token can be revoked before its locally recorded expiry. Force the
        # normal app-token path to refresh, then retry this Pin exactly once.
        os.environ["PINTEREST_ANALYTICS_ACCESS_TOKEN_EXPIRES_AT"] = "0"
        refreshed_token = get_pinterest_analytics_access_token()
        return request(refreshed_token)


def sync_pinterest_pin_analytics() -> dict:
    """Fetch a 90-day organic performance snapshot for recently published Pins."""
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=89)
    pins = db(
        "pinterest_pins", "GET", None,
        "select=id,pinterest_pin_id,published_at,manual_published_at,created_at&status=in.(published,manual_published)"
        "&pinterest_pin_id=not.is.null&or=(published_at.gte."
        + urllib.parse.quote((datetime.now(timezone.utc) - timedelta(days=90)).isoformat(), safe=":")
        + ",manual_published_at.gte."
        + urllib.parse.quote((datetime.now(timezone.utc) - timedelta(days=90)).isoformat(), safe=":")
        + ")&order=created_at.desc&limit=100",
    )
    if not pins:
        return {"pins_checked": 0, "snapshots_saved": 0, "errors": []}
    token = get_pinterest_analytics_access_token()
    stored = 0
    manual_snapshots_preserved = 0
    errors = []
    metric_types = "IMPRESSION,SAVE,PIN_CLICK,OUTBOUND_CLICK,ENGAGEMENT_RATE,OUTBOUND_CLICK_RATE"
    for pin in pins:
        pinterest_pin_id = str(pin.get("pinterest_pin_id") or "").strip()
        if not pinterest_pin_id:
            continue
        query = urllib.parse.urlencode({
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "metric_types": metric_types,
        })
        url = "https://api.pinterest.com/v5/pins/" + urllib.parse.quote(pinterest_pin_id, safe="") + "/analytics?" + query
        try:
            metrics = fetch_pinterest_pin_analytics(url, token)
            # Carry a refreshed token forward for the remaining Pins in this batch.
            token = os.getenv("PINTEREST_ANALYTICS_ACCESS_TOKEN", token).strip() or token
            existing_snapshot = db(
                "pinterest_pin_analytics", "GET", None,
                "select=id,metrics&pin_id=eq." + urllib.parse.quote(str(pin["id"]), safe="")
                + "&period_start=eq." + start_date.isoformat()
                + "&period_end=eq." + end_date.isoformat() + "&limit=1",
            ) or []
            if existing_snapshot and (existing_snapshot[0].get("metrics") or {}).get("jrc_source") == "manual":
                manual_snapshots_preserved += 1
                continue
            db("pinterest_pin_analytics", "POST", {
                "pin_id": pin["id"],
                "pinterest_pin_id": pinterest_pin_id,
                "period_start": start_date.isoformat(),
                "period_end": end_date.isoformat(),
                "metrics": metrics,
                "fetched_at": now(),
            }, "on_conflict=pin_id,period_start,period_end")
            stored += 1
        except PinterestTrendsAuthError:
            # Token refresh failure is batch-wide; stop instead of retrying the
            # same broken credential exchange once per Pin.
            raise
        except Exception as exc:
            errors.append({"pin_id": pin["id"], "error": str(exc)[:400]})
    return {
        "pins_checked": len(pins),
        "snapshots_saved": stored,
        "manual_snapshots_preserved": manual_snapshots_preserved,
        "errors": errors[:20],
    }


def process_pin_analytics_sync(task: dict) -> None:
    try:
        result = sync_pinterest_pin_analytics()
        db("agent_tasks", "PATCH", {
            "status": "completed", "result": result, "completed_at": now(),
            "error_message": None,
        }, "id=eq." + str(task["id"]))
        log(task["id"], "pinterest_pin_analytics_synced", result)
    except Exception as exc:
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": str(exc)[:1200], "completed_at": now(),
        }, "id=eq." + str(task["id"]))
        log(task["id"], "pinterest_pin_analytics_failed", {"error": str(exc)[:1200]})


def process_manual_pin_analytics(task: dict) -> None:
    """Validate and store admin-entered Pinterest metrics without requiring API access."""
    try:
        data = task.get("input") or {}
        pin_id = str(data.get("pin_id") or "").strip()
        pinterest_pin_id = str(data.get("pinterest_pin_id") or "").strip()
        period_start = datetime.strptime(str(data.get("period_start") or ""), "%Y-%m-%d").date()
        period_end = datetime.strptime(str(data.get("period_end") or ""), "%Y-%m-%d").date()
        if not pin_id or not pinterest_pin_id.isdigit():
            raise ValueError("A saved Pin record and numeric Pinterest Pin ID are required.")
        if period_end < period_start:
            raise ValueError("Analytics period end must be on or after the start date.")
        raw_metrics = data.get("metrics") or {}
        metric_map = {
            "impressions": "IMPRESSION",
            "saves": "SAVE",
            "outbound_clicks": "OUTBOUND_CLICK",
            "pin_clicks": "PIN_CLICK",
        }
        summary_metrics = {}
        for input_key, api_key in metric_map.items():
            raw_value = raw_metrics.get(input_key, 0)
            if isinstance(raw_value, bool):
                raise ValueError(f"{input_key} must be a non-negative whole number.")
            try:
                number = float(raw_value)
            except (TypeError, ValueError):
                raise ValueError(f"{input_key} must be a non-negative whole number.") from None
            if not math.isfinite(number) or number < 0 or not number.is_integer() or number > 2_147_483_647:
                raise ValueError(f"{input_key} must be a non-negative whole number no greater than 2,147,483,647.")
            summary_metrics[api_key] = int(number)

        pins = db(
            "pinterest_pins", "GET", None,
            "select=id,pinterest_pin_id,status&id=eq."
            + urllib.parse.quote(pin_id, safe="")
            + "&status=in.(published,manual_published)&limit=1",
        ) or []
        if not pins or str(pins[0].get("pinterest_pin_id") or "").strip() != pinterest_pin_id:
            raise ValueError("The saved Pinterest Pin ID does not match a published Pin in Market Hunter.")

        existing_snapshot = db(
            "pinterest_pin_analytics", "GET", None,
            "select=id,metrics&pin_id=eq." + urllib.parse.quote(pin_id, safe="")
            + "&period_start=eq." + period_start.isoformat()
            + "&period_end=eq." + period_end.isoformat() + "&limit=1",
        ) or []
        if existing_snapshot and (existing_snapshot[0].get("metrics") or {}).get("jrc_source") != "manual":
            raise ValueError("An API-synced snapshot already exists for this date range. Choose a different range so API data is not overwritten.")
        metrics_payload = {
            "all": {"summary_metrics": summary_metrics},
            "jrc_source": "manual",
            "jrc_entered_at": now(),
        }
        db("pinterest_pin_analytics", "POST", {
            "pin_id": pin_id,
            "pinterest_pin_id": pinterest_pin_id,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "metrics": metrics_payload,
            "fetched_at": now(),
        }, "on_conflict=pin_id,period_start,period_end")
        result = {
            "pin_id": pin_id,
            "pinterest_pin_id": pinterest_pin_id,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "metrics": summary_metrics,
            "source": "manual",
        }
        db("agent_tasks", "PATCH", {
            "status": "completed", "result": result, "completed_at": now(),
            "error_message": None,
        }, "id=eq." + str(task["id"]))
        log(task["id"], "pinterest_pin_analytics_recorded_manually", result)
    except Exception as exc:
        message = str(exc)[:1200]
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": message, "completed_at": now(),
        }, "id=eq." + str(task["id"]))
        log(task["id"], "pinterest_pin_analytics_manual_failed", {"error": message})



def ensure_premium_pin_graphics() -> dict:
    """Refresh old agent-generated informational draft artwork in small batches.

    Supports both candidate-linked drafts and Pinterest-topic drafts, which are
    linked directly to an opportunity. Only unapproved informational drafts
    are eligible; a v3 original-art marker makes each refresh idempotent.
    """
    pins = db(
        "pinterest_pins", "GET", None,
        "select=id,product_candidate_id,opportunity_id,title,creative_angle,image_url"
        "&agent_generated=eq.true&pin_type=eq.informational&status=eq.draft"
        "&image_url=not.is.null&order=created_at.asc&limit=100",
    ) or []
    assets = db(
        "media_assets", "GET", None,
        "select=id,public_url,alt_text&bucket=eq.jrc-pins&limit=500",
    ) or []
    alt_by_url = {
        str(row.get("public_url") or ""): str(row.get("alt_text") or "")
        for row in assets if row.get("public_url")
    }
    checked = 0
    attempted = 0
    refreshed = 0
    errors = []
    for pin in pins:
        image_url = str(pin.get("image_url") or "").strip()
        if not image_url:
            continue
        checked += 1
        alt_text = alt_by_url.get(image_url, "")
        if has_verified_photo_provenance(alt_text):
            continue
        # Current v3 artwork is already the accepted creative format; only
        # older legacy graphics are candidates for a photo refresh.
        if alt_text.startswith("JRC Finds original Pin artwork v3:"):
            continue
        # Topic-generated Pins use opportunity_id as the storage folder;
        # candidate-generated Pins use product_candidate_id.
        asset_owner_id = pin.get("product_candidate_id") or pin.get("opportunity_id")
        if not asset_owner_id:
            continue
        if attempted >= 6:
            break
        attempted += 1
        try:
            new_url = upload_pin_asset(
                str(asset_owner_id), pin, attempted - 1,
                allow_photo=True, require_photo=False,
            )
            updated = db(
                "pinterest_pins", "PATCH", {"image_url": new_url},
                "id=eq." + urllib.parse.quote(str(pin["id"]), safe="")
                + "&status=eq.draft&pin_type=eq.informational",
            )
            if updated:
                refreshed += 1
                alt_by_url[new_url] = "JRC Finds original Pin artwork v3: refreshed graphic"
        except Exception as exc:
            errors.append({"pin_id": pin.get("id"), "error": str(exc)[:400]})
    if refreshed:
        print(f"[{now()}] Refreshed {refreshed} old informational Pin graphics with licensed photos when available and original artwork otherwise")
    return {"pins_checked": checked, "graphics_refreshed": refreshed, "errors": errors[:10]}


def run_once() -> bool:
    task_types = "market_scan,pinterest_trends_scan,topic_pin_drafts,product_scout,pin_analytics_sync,manual_pin_analytics,user_topic_suggestion"
    if os.getenv("JRC_PIN_RENDER_ENABLED", "true").strip().lower() in ("1", "true", "yes", "on"):
        task_types += ",pin_render"
    has_access_token = bool(os.getenv("PINTEREST_ACCESS_TOKEN", "").strip())
    has_refresh_credentials = all(os.getenv(key, "").strip() for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET", "PINTEREST_REFRESH_TOKEN"
    ))
    # Approved Pins get priority as soon as Pinterest credentials exist.
    # The worker remains single-threaded and processes one write at a time.
    # Without credentials, publishing tasks remain pending and untouched.
    tasks = []
    if has_access_token or has_refresh_credentials:
        tasks = db(
            "agent_tasks", "GET", None,
            "select=*&status=eq.pending&task_type=eq.pin_publish&order=created_at.asc&limit=1",
        ) or []
    if not tasks:
        tasks = db(
            "agent_tasks", "GET", None,
            "select=*&status=eq.pending&task_type=in.(" + task_types + ")&order=created_at.asc&limit=1",
        )
    if not tasks:
        return False
    task = tasks[0]
    claimed = db(
        "agent_tasks", "PATCH",
        {"status": "in_progress", "started_at": now()},
        f"id=eq.{task['id']}&status=eq.pending",
    )
    if not claimed:
        return False
    if task["task_type"] == "market_scan":
        process_scan(task)
    elif task["task_type"] == "pinterest_trends_scan":
        process_pinterest_trends_scan(task)
    elif task["task_type"] == "topic_pin_drafts":
        process_topic_pin_drafts(task)
    elif task["task_type"] == "user_topic_suggestion":
        process_user_topic_suggestion(task)
    elif task["task_type"] == "product_scout":
        process_product_scout(task)
    elif task["task_type"] == "pin_render":
        process_pin_render(task)
    elif task["task_type"] == "pin_publish":
        process_pin_publish(task)
    elif task["task_type"] == "pin_analytics_sync":
        process_pin_analytics_sync(task)
    elif task["task_type"] == "manual_pin_analytics":
        process_manual_pin_analytics(task)
    return True



def missing_pin_render_owners(pins: list[dict]) -> list[dict]:
    """Group image-less draft Pins by the owner ID accepted by upload_pin_asset."""
    owners = set()
    for pin in pins:
        candidate_id = str(pin.get("product_candidate_id") or "").strip()
        opportunity_id = str(pin.get("opportunity_id") or "").strip()
        if candidate_id:
            owners.add(("candidate_id", candidate_id))
        elif opportunity_id:
            owners.add(("opportunity_id", opportunity_id))
    return [
        {"owner_field": field, "owner_id": owner_id}
        for field, owner_id in sorted(owners)
    ]



def ensure_missing_opportunity_guide_links(batch_size: int = 100) -> dict:
    """Backfill published JRC guides for existing, untouched informational drafts.

    The acceptance report classifies a Pin by daily_slot OR pin_type. Mirror
    that rule here: older rows can have daily_slot='informational' while
    pin_type is unset or legacy-valued. Reuse an existing published guide
    even if its opportunity is no longer marked approved; only create a new
    public guide when the opportunity is currently approved.
    """
    pins = db_all(
        "pinterest_pins",
        "select=id,opportunity_id,article_id,destination_url,manual_upload_copied_at,pin_type,daily_slot"
        "&agent_generated=eq.true&status=eq.draft"
        "&opportunity_id=not.is.null&order=created_at.asc",
        max_rows=10000,
    )
    guide_prefix = jrc_guide_url("")
    existing_guides = db_all(
        "articles", "select=id,slug,status,opportunity_id&agent_generated=eq.true", max_rows=10000,
    )
    guides_by_id = {str(row.get("id") or ""): row for row in existing_guides if row.get("id")}
    published_guides_by_opportunity = {
        str(row.get("opportunity_id") or ""): row
        for row in existing_guides
        if row.get("opportunity_id") and row.get("status") == "published" and row.get("slug")
    }
    pending_by_opportunity: dict[str, list[dict]] = {}
    for pin in pins:
        opportunity_id = str(pin.get("opportunity_id") or "").strip()
        if not opportunity_id or pin.get("manual_upload_copied_at"):
            continue
        slot = str(pin.get("daily_slot") or pin.get("pin_type") or "").casefold()
        if slot != "informational":
            continue
        destination = str(pin.get("destination_url") or "").strip()
        guide = guides_by_id.get(str(pin.get("article_id") or ""))
        if (guide and guide.get("status") == "published" and guide.get("slug")
                and destination == jrc_guide_url(str(guide["slug"]))):
            continue
        if destination and not destination.startswith(guide_prefix):
            continue
        pending_by_opportunity.setdefault(opportunity_id, []).append(pin)

    checked = guides_reused = repaired = skipped_unapproved = 0
    errors = []
    limit = max(1, min(100, int(batch_size)))
    for opportunity_id, opportunity_pins in list(pending_by_opportunity.items())[:limit]:
        checked += 1
        try:
            guide = published_guides_by_opportunity.get(opportunity_id)
            if not guide:
                rows = db(
                    "agent_opportunities", "GET", None,
                    "select=id,opportunity_title,niche,status&id=eq."
                    + urllib.parse.quote(opportunity_id, safe="") + "&limit=1",
                ) or []
                if not rows or rows[0].get("status") != "approved":
                    skipped_unapproved += 1
                    continue
                guide = ensure_opportunity_guide(rows[0])
            if not guide:
                continue
            if not guide.get("id") or not guide.get("slug"):
                raise RuntimeError("Generated guide did not return its ID and public slug.")
            guide_url = jrc_guide_url(str(guide["slug"]))
            guides_reused += 1
            for pin in opportunity_pins:
                if (str(pin.get("article_id") or "") == str(guide["id"])
                        and str(pin.get("destination_url") or "").strip() == guide_url):
                    continue
                changed = db(
                    "pinterest_pins", "PATCH",
                    {"article_id": guide["id"], "destination_url": guide_url},
                    "id=eq." + urllib.parse.quote(str(pin["id"]), safe="")
                    + "&status=eq.draft&manual_upload_copied_at=is.null",
                ) or []
                if changed:
                    repaired += 1
        except Exception as exc:
            errors.append({"opportunity_id": opportunity_id, "error": str(exc)[:400]})
    result = {
        "draft_pins_checked": len(pins),
        "informational_drafts_missing_guides": sum(len(rows) for rows in pending_by_opportunity.values()),
        "opportunities_checked": checked,
        "guides_created_or_reused": guides_reused,
        "pins_repaired": repaired,
        "skipped_unapproved_opportunities": skipped_unapproved,
        "errors": errors[:10],
        "opportunities_remaining": max(0, len(pending_by_opportunity) - checked),
    }
    print(
        f"[{now()}] Guide-link recovery: scanned {result['draft_pins_checked']} drafts; "
        f"{result['informational_drafts_missing_guides']} eligible Pins need links; "
        f"repaired {repaired}; skipped {skipped_unapproved} unapproved opportunities; "
        f"{len(errors)} errors"
    )
    return result


def ensure_missing_pin_render_tasks() -> dict:
    """Recover candidate- and opportunity-linked draft Pins missing images.

    A failed render task is not retried in a tight loop. Once its six-hour
    cooldown expires, one new task is queued for that owner. Existing pending
    or in-progress tasks always prevent duplicate work.
    """
    pins = db(
        "pinterest_pins", "GET", None,
        "select=id,product_candidate_id,opportunity_id&agent_generated=eq.true"
        "&status=eq.draft&image_url=is.null"
        "&or=(product_candidate_id.not.is.null,opportunity_id.not.is.null)&limit=1000",
    ) or []
    owners = missing_pin_render_owners(pins)
    queued = 0
    cooling_down = 0
    already_pending = 0
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    for owner in owners:
        owner_field = owner["owner_field"]
        owner_id = owner["owner_id"]
        encoded_id = urllib.parse.quote(owner_id, safe="")
        json_key = "candidate_id" if owner_field == "candidate_id" else "opportunity_id"
        pending = db(
            "agent_tasks", "GET", None,
            "select=id&task_type=eq.pin_render&status=in.(pending,in_progress)"
            "&input->>" + json_key + "=eq." + encoded_id + "&limit=1",
        ) or []
        if pending:
            already_pending += 1
            continue
        recent = db(
            "agent_tasks", "GET", None,
            "select=id&task_type=eq.pin_render&status=in.(completed,failed)"
            "&input->>" + json_key + "=eq." + encoded_id
            + "&completed_at=gte." + urllib.parse.quote(cutoff, safe=":") + "&limit=1",
        ) or []
        if recent:
            cooling_down += 1
            continue
        db("agent_tasks", "POST", {
            "task_type": "pin_render",
            "status": "pending",
            "input": {
                json_key: owner_id,
                "requested_from": "automatic_missing_image_recovery",
                "retry_count": 0,
            },
        })
        queued += 1
    result = {
        "missing_image_pins": len(pins),
        "owners_checked": len(owners),
        "tasks_queued": queued,
        "already_pending": already_pending,
        "cooling_down": cooling_down,
    }
    if queued:
        print(f"[{now()}] Queued recovery rendering for {queued} owners with missing Pin images")
    return result


def ensure_daily_pin_plan() -> None:
    """Assign the generated topic batches to the rolling publishing calendar."""
    from datetime import date
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo(os.getenv('JRC_TIMEZONE', 'America/Denver'))).date()
    eligible = db_all(
        "pinterest_pins",
        "select=id,title,pin_type,created_at,opportunity_id&status=in.(draft,ready)&planned_publish_date=is.null"
        "&order=created_at.asc,id.asc",
        max_rows=10000,
    )
    if not eligible:
        return
    planned = db_all(
        "pinterest_pins",
        "select=id,title,pin_type,opportunity_id,planned_publish_date,daily_slot,daily_slot_position"
        "&status=in.(draft,ready,queued,publishing,published,manual_published,publish_failed,publish_unknown)"
        "&planned_publish_date=not.is.null"
        "&planned_publish_date=gte." + today.isoformat()
        + "&order=planned_publish_date.asc,id.asc",
        max_rows=10000,
    )
    # Resolve the parent opportunity once, then attach a broad family to both
    # new and already-planned Pins so the calendar can space related batches.
    opportunity_ids = sorted({
        str(pin.get("opportunity_id") or "")
        for pin in eligible + planned if pin.get("opportunity_id")
    })
    opportunity_titles = {}
    if opportunity_ids:
        id_filter = ",".join(urllib.parse.quote(value, safe="") for value in opportunity_ids)
        opportunities = db(
            "agent_opportunities", "GET", None,
            "select=id,opportunity_title&id=in.(" + id_filter + ")&limit=1000",
        ) or []
        opportunity_titles = {
            str(row.get("id")): str(row.get("opportunity_title") or "")
            for row in opportunities
        }
    for pin in eligible + planned:
        title = opportunity_titles.get(str(pin.get("opportunity_id") or ""), "")
        pin["topic_family"] = normalize_topic_family(title or pin.get("title") or "")
    assignments = build_daily_assignments(eligible, planned, today, commercial_per_day=100, informational_per_day=100, horizon_days=30)
    for assignment in assignments:
        pin_id = urllib.parse.quote(str(assignment.pop("id")), safe="")
        updated = db("pinterest_pins", "PATCH", assignment,
                     "id=eq." + pin_id + "&planned_publish_date=is.null")
        if not updated:
            print(f"[{now()}] Daily plan assignment skipped for Pin {pin_id}; it may have changed")
    if assignments:
        print(f"[{now()}] Added {len(assignments)} Pins to the rolling daily content plan")



def should_replenish_completed_topic_task(task: dict) -> bool:
    """Avoid re-queuing a completed market batch that produced no new Pins.

    A zero-output batch means the market has exhausted its currently available
    distinct creative angles (or its effective capacity changed during execution).
    Re-running it on every scheduler pass creates pointless database churn.
    Older completed tasks without a result remain eligible for one safe top-up.
    """
    result = task.get("result")
    if not isinstance(result, dict) or "pin_drafts_created" not in result:
        return True
    try:
        # A zero target means the scheduler had no capacity at that moment,
        # not that the market ran out of distinct creative angles. Allow a
        # later scheduler pass to top it up if capacity becomes available.
        if "daily_target" in result and int(result.get("daily_target") or 0) <= 0:
            return True
        return int(result.get("pin_drafts_created") or 0) > 0
    except (TypeError, ValueError):
        return False


def focus_topics(topics: list[dict]) -> list[dict]:
    """Drop skipped words and, when any exist, keep only rising Pinterest shopping markets."""
    skip = [t.strip().casefold() for t in os.getenv("JRC_SKIP_TERMS", "").split(",") if t.strip()]
    kept = [t for t in topics if not any(term in t["topic"].casefold() for term in skip)]
    rising = [t for t in kept if (t.get("pinterest_category_outbound_click_mom_pct") or 0) > 0]
    return rising or kept


def ensure_daily_topic_pin_generation() -> dict:
    """Select active markets and queue linkless informational Pins within the daily capacity."""
    from zoneinfo import ZoneInfo
    local_now = datetime.now(ZoneInfo(os.getenv("JRC_TIMEZONE", "America/Denver")))
    production_date = local_now.date().isoformat()
    day_start_utc = local_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    lookback = (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat()
    opportunities = db_all(
        "agent_opportunities",
        "select=id,opportunity_title,niche,status,score,score_explanation,last_seen_at"
        "&status=in.(discovered,approved)&order=score.desc,id.asc",
        max_rows=10000,
    )
    if not opportunities:
        print(f"[{now()}] Informational scheduler: no active market opportunities found")
        return {"topics_considered": 0, "tasks_queued": 0}
    pending_topic_tasks = db(
        "agent_tasks", "GET", None,
        "select=id&task_type=eq.topic_pin_drafts&status=in.(pending,in_progress)&limit=1",
    ) or []
    if pending_topic_tasks:
        print(f"[{now()}] Informational scheduler: waiting for existing topic batch {pending_topic_tasks[0].get('id')}")
        return {"topics_considered": len(opportunities), "tasks_queued": 0,
                "reason": "A topic batch is already pending or in progress."}
    informational_budget = remaining_informational_pin_budget()
    if informational_budget <= 0:
        print(f"[{now()}] Informational scheduler: daily informational Pin capacity is exhausted")
        return {"topics_considered": len(opportunities), "tasks_queued": 0,
                "reason": "The daily informational Pin capacity has been reached."}

    all_opportunities = db_all(
        "agent_opportunities",
        "select=id,opportunity_title,niche,status",
        max_rows=10000,
    )
    pins = db_all(
        "pinterest_pins",
        "select=id,opportunity_id,status,pin_type,agent_generated&opportunity_id=not.is.null"
        "&agent_generated=eq.true&order=id.asc",
        max_rows=10000,
    )
    analytics = db_all(
        "pinterest_pin_analytics",
        "select=pin_id,metrics,period_end&period_end=gte." + lookback + "&order=pin_id.asc,period_end.asc",
        max_rows=10000,
    )
    active = choose_active_topics(
        opportunities, pins, analytics, max_topics=500,
        family_pin_limit=topic_pin_limit(),
        family_opportunities=all_opportunities,
    )
    active = focus_topics(active)
    topic_pin_counts: dict[str, int] = {}
    for pin in pins:
        topic_id = str(pin.get("opportunity_id") or "")
        if topic_id:
            topic_pin_counts[topic_id] = topic_pin_counts.get(topic_id, 0) + 1
    queued = 0
    for topic in active:
        if topic.get("market_stage") == "fading":
            # Keep the market visible in research, but stop creating fresh Pins
            # until new evidence shows the decline has reversed.
            continue
        opportunity_id = str(topic["id"])
        topic_count = topic_pin_counts.get(opportunity_id, 0)
        topic_remaining = remaining_topic_pin_capacity(topic_count)
        if topic_remaining <= 0:
            # Move to the next ranked market instead of flooding one topic.
            continue
        encoded_id = urllib.parse.quote(opportunity_id, safe="")
        if topic["status"] == "discovered":
            db(
                "agent_opportunities", "PATCH", {"status": "approved"},
                "id=eq." + encoded_id + "&status=eq.discovered",
            )
        board_name = board_for_topic(
            " ".join((topic["topic"], topic.get("niche") or ""))
        )[:50]
        board_setting = ensure_board_setting(board_name)
        board_daily_target = max(0, min(10, int(board_setting.get("daily_target") or 0)))
        board_remaining = remaining_board_daily_pin_budget(board_name, board_daily_target)
        target = min(10, board_remaining, informational_budget, topic_remaining)
        remaining_target = min(informational_budget, topic_remaining, target)
        if remaining_target == 0:
            continue
        existing_tasks = db(
            "agent_tasks", "GET", None,
            "select=id,status,input&task_type=eq.topic_pin_drafts"
            "&status=in.(pending,in_progress,completed,failed)"
            "&input->>opportunity_id=eq." + encoded_id
            + "&input->>production_date=eq." + production_date + "&limit=1",
        ) or []
        if existing_tasks:
            previous = existing_tasks[0]
            previous_input = dict(previous.get("input") or {})
            if previous.get("status") == "failed":
                retry_count = int(previous_input.get("retry_count") or 0)
                if retry_count < 1:
                    previous_input["retry_count"] = retry_count + 1
                    previous_input["daily_target"] = remaining_target
                    previous_input["requested_from"] = "automatic_daily_topic_retry"
                    db("agent_tasks", "PATCH", {
                        "status": "pending",
                        "input": previous_input,
                        "error_message": None,
                        "started_at": None,
                        "completed_at": None,
                    }, "id=eq." + urllib.parse.quote(str(previous["id"]), safe="") + "&status=eq.failed")
                    queued += 1
            elif previous.get("status") == "completed" and should_replenish_completed_topic_task(previous):
                # Top up when a previous batch actually produced Pins. If it
                # produced zero, stop retrying the same exhausted creative set
                # on every scheduler pass. A later production day starts a fresh task.
                previous_input["daily_target"] = remaining_target
                previous_input["batch_number"] = int(previous_input.get("batch_number") or 0) + 1
                previous_input["requested_from"] = "automatic_daily_topic_replenishment"
                db("agent_tasks", "PATCH", {
                    "status": "pending",
                    "input": previous_input,
                    "error_message": None,
                    "started_at": None,
                    "completed_at": None,
                }, "id=eq." + urllib.parse.quote(str(previous["id"]), safe="") + "&status=eq.completed")
                queued += 1
            continue
        db("agent_tasks", "POST", {
            "task_type": "topic_pin_drafts",
            "status": "pending",
            "input": {
                "opportunity_id": opportunity_id,
                "production_date": production_date,
                "daily_target": remaining_target,
                "topic_pin_limit": topic_pin_limit(),
                "topic_pin_count_before_queue": topic_count,
                "performance": topic["performance"],
                "retry_count": 0,
                "requested_from": "automatic_daily_topic_production",
            },
        })
        queued += 1
        # Queue one topic at a time; the next scheduler pass fills the next
        # market slot without creating duplicate batches for the same topic.
        break
    result = {
        "topics_considered": len(opportunities),
        "active_topics": len(active),
        "tasks_queued": queued,
        "production_type": "informational_linkless_original_artwork",
        "production_date": production_date,
        "informational_budget_remaining_before_queue": informational_budget,
    }
    if queued:
        print(f"[{now()}] Queued daily informational Pin production for {queued} active market topics")
    return result


def ensure_scheduled_pin_analytics_sync() -> None:
    """Queue daily Pin analytics when app or user read credentials are configured."""
    has_access_token = bool(os.getenv("PINTEREST_ACCESS_TOKEN", "").strip())
    has_analytics_token = bool(os.getenv("PINTEREST_ANALYTICS_ACCESS_TOKEN", "").strip())
    has_app_credentials = all(os.getenv(key, "").strip() for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET"
    ))
    has_refresh_credentials = all(os.getenv(key, "").strip() for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET", "PINTEREST_REFRESH_TOKEN"
    ))
    if not (has_access_token or has_analytics_token or has_app_credentials or has_refresh_credentials):
        return
    eligible_since = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    eligible_pins = db(
        "pinterest_pins", "GET", None,
        "select=id&pinterest_pin_id=not.is.null&status=in.(published,manual_published)"
        "&or=(published_at.gte." + urllib.parse.quote(eligible_since, safe=":")
        + ",manual_published_at.gte." + urllib.parse.quote(eligible_since, safe=":")
        + ")&limit=1",
    )
    if not eligible_pins:
        return
    since = (datetime.now(timezone.utc) - timedelta(hours=23)).isoformat()
    retry_after = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    recent = db("agent_tasks", "GET", None,
        "select=id&task_type=eq.pin_analytics_sync&status=eq.completed&completed_at=gte."
        + urllib.parse.quote(since, safe=":") + "&limit=1")
    recent_failure = db("agent_tasks", "GET", None,
        "select=id&task_type=eq.pin_analytics_sync&status=eq.failed&completed_at=gte."
        + urllib.parse.quote(retry_after, safe=":") + "&limit=1")
    pending = db("agent_tasks", "GET", None,
        "select=id&task_type=eq.pin_analytics_sync&status=in.(pending,in_progress)&limit=1")
    if not recent and not recent_failure and not pending:
        db("agent_tasks", "POST", {
            "task_type": "pin_analytics_sync", "status": "pending",
            "input": {"requested_from": "automatic_daily_schedule"},
        })
        print(f"[{now()}] Queued daily Pinterest Pin analytics refresh")


def ensure_scheduled_market_scan() -> None:
    """Queue recurring free-source market discovery even without Pinterest API access."""
    hours = max(1, min(168, int(os.getenv("AUTO_FREE_SCAN_INTERVAL_HOURS", "24"))))
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    recent = db(
        "agent_research_runs", "GET", None,
        "select=id&run_type=eq.market_scan&status=eq.completed&created_at=gte."
        + urllib.parse.quote(since, safe=":") + "&limit=1",
    )
    retry_after = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    recent_failure = db(
        "agent_research_runs", "GET", None,
        "select=id&run_type=eq.market_scan&status=eq.failed&created_at=gte."
        + urllib.parse.quote(retry_after, safe=":") + "&limit=1",
    )
    pending = db(
        "agent_tasks", "GET", None,
        "select=id&task_type=eq.market_scan&status=in.(pending,in_progress)&limit=1",
    )
    if not recent and not recent_failure and not pending:
        db("agent_tasks", "POST", {
            "task_type": "market_scan",
            "status": "pending",
            "input": {"requested_from": "automatic_free_market_discovery", "region": "US"},
        })
        print(f"[{now()}] Queued scheduled free-source market discovery")


def ensure_scheduled_pinterest_trends_scan() -> None:
    """Queue one official Pinterest shopping-discovery scan per configured interval."""
    has_trends_token = bool(os.getenv("PINTEREST_TRENDS_ACCESS_TOKEN", "").strip())
    has_client_credentials = all(os.getenv(key, "").strip() for key in ("PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET"))
    has_oauth_token = bool(os.getenv("PINTEREST_ACCESS_TOKEN", "").strip())
    has_oauth_refresh = all(os.getenv(key, "").strip() for key in ("PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET", "PINTEREST_REFRESH_TOKEN"))
    if not (has_trends_token or has_client_credentials or has_oauth_token or has_oauth_refresh):
        return
    hours = max(1, int(os.getenv("AUTO_SCAN_INTERVAL_HOURS", "24")))
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    recent = db("agent_research_runs", "GET", None,
        "select=id&run_type=eq.pinterest_trends_scan&status=eq.completed&created_at=gte."
        + urllib.parse.quote(since, safe=":") + "&limit=1")
    latest_completed = db("agent_research_runs", "GET", None,
        "select=id,metrics&run_type=eq.pinterest_trends_scan&status=eq.completed"
        "&order=created_at.desc&limit=1") or []
    latest_metrics = (latest_completed[0].get("metrics") or {}) if latest_completed else {}
    keyword_error_needs_compatible_rescan = (
        any(item.get("source") == "Pinterest trending keywords"
            for item in (latest_metrics.get("source_errors") or []) if isinstance(item, dict))
        and not latest_metrics.get("source_skips")
    )
    if keyword_error_needs_compatible_rescan:
        # Re-run once with the new opt-in policy instead of waiting a full day.
        recent = []
    retry_after = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    recent_failure = db("agent_research_runs", "GET", None,
        "select=id&run_type=eq.pinterest_trends_scan&status=eq.failed&created_at=gte."
        + urllib.parse.quote(retry_after, safe=":") + "&limit=1")
    pending = db("agent_tasks", "GET", None,
        "select=id&task_type=eq.pinterest_trends_scan&status=in.(pending,in_progress)&limit=1")
    if not recent and not recent_failure and not pending:
        db("agent_tasks", "POST", {
            "task_type": "pinterest_trends_scan",
            "status": "pending",
            "input": {"requested_from": "automatic_pinterest_discovery", "region": "US",
                      "trend_type": "growing", "limit": 50,
                      "include_keywords": pinterest_keyword_trends_enabled()},
        })
        print(f"[{now()}] Queued scheduled Pinterest shopping-discovery scan")


def startup_recovery_with_retry(max_attempts: int | None = None) -> bool:
    """Retry the initial Supabase recovery if the network is not ready at boot."""
    attempts = max_attempts or max(1, min(10, int(os.getenv("STARTUP_RECOVERY_ATTEMPTS", "5"))))
    for attempt in range(attempts):
        try:
            recover_stale_tasks()
            return True
        except Exception as exc:
            if attempt + 1 >= attempts:
                raise
            delay = min(60, 5 * (2 ** attempt))
            print(f"[{now()}] Startup recovery unavailable ({exc}); retrying in {delay}s")
            time.sleep(delay)
    return False



LEGACY_INFORMATIONAL_TOPIC_ANGLES = (
    "Quick reference", "Planning checklist", "Questions to ask",
    "Feature comparison", "Everyday use", "Common mistakes",
    "Important features", "Comparison guide", "Before buying",
    "Details to check", "Narrow options", "Practical guide",
)


def is_legacy_mislabeled_topic_draft(pin: dict) -> bool:
    """Identify old save-first topic drafts incorrectly marked commercial."""
    angle = str(pin.get("creative_angle") or "")
    destination = str(pin.get("destination_url") or "")
    return (
        str(pin.get("status") or "") == "draft"
        and str(pin.get("pin_type") or "") == "commercial"
        and pin.get("agent_generated") is True
        and bool(destination)
        and destination.startswith("https://www.amazon.com/s?")
        and any(angle.startswith(prefix + " — ") for prefix in LEGACY_INFORMATIONAL_TOPIC_ANGLES)
    )


def repair_legacy_commercial_drafts_until_affiliate_ready() -> dict:
    """Safely downgrade all old drafts until affiliate integration is authorized.

    Runs once at worker startup. Only agent-generated Pins still in draft status
    are eligible; queued, approved, publishing, published, and manual Pins are
    never modified.
    """
    candidates = db(
        "agent_product_candidates", "GET", None,
        "select=id,status,asin,amazon_url,listing_verified_at,affiliate_url,affiliate_link_verified_at,affiliate_status"
        "&status=in.(pin_drafts_created,needs_listing_review,verified)&limit=500",
    ) or []
    repaired = 0
    candidates_reset = 0
    skipped_verified = 0
    eligible_candidate_destinations = {}
    affiliate_program_approved = os.getenv("JRC_AMAZON_ASSOCIATES_APPROVED", "false").strip().lower() in ("1", "true", "yes", "on")
    affiliate_integration_enabled = os.getenv("JRC_AFFILIATE_INTEGRATION_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")
    commercial_stage_enabled = affiliate_program_approved and affiliate_integration_enabled
    for candidate in candidates:
        if (commercial_stage_enabled
                and verified_amazon_product_url(candidate)
                and verified_amazon_affiliate_url(candidate)):
            eligible_candidate_destinations[str(candidate["id"])] = verified_amazon_affiliate_url(candidate)
            skipped_verified += 1
            continue
        candidate_id = urllib.parse.quote(str(candidate["id"]), safe="")
        pins = db(
            "pinterest_pins", "GET", None,
            "select=id&product_candidate_id=eq." + candidate_id
            + "&agent_generated=eq.true&pin_type=eq.commercial&status=eq.draft&limit=100",
        ) or []
        for pin in pins:
            changed = db(
                "pinterest_pins", "PATCH",
                {
                    "pin_type": "informational",
                    "destination_url": None,
                    "image_url": None,
                    "creative_angle": "Informational checklist — product listing or affiliate destination not yet authorized",
                },
                "id=eq." + urllib.parse.quote(str(pin["id"]), safe="")
                + "&status=eq.draft&pin_type=eq.commercial",
            )
            if changed:
                repaired += 1
        current_status = str(candidate.get("status") or "")
        if current_status in {"pin_drafts_created", "needs_listing_review"}:
            next_status = "verified" if verified_amazon_product_url(candidate) else "needs_listing_review"
            if next_status != current_status:
                changed = db(
                    "agent_product_candidates", "PATCH",
                    {"status": next_status},
                    "id=eq." + candidate_id + "&status=eq." + urllib.parse.quote(current_status, safe=""),
                )
                if changed:
                    candidates_reset += 1
    # Final safety sweep: no agent-generated commercial draft may remain
    # unless its exact candidate has both a verified listing and an authorized
    # affiliate destination. This also catches old topic drafts with no URL.
    topic_rows = db(
        "pinterest_pins", "GET", None,
        "select=id,product_candidate_id,creative_angle,destination_url,image_url"
        "&agent_generated=eq.true&pin_type=eq.commercial&status=eq.draft&limit=1000",
    ) or []
    topic_repaired = 0
    for pin in topic_rows:
        candidate_id = str(pin.get("product_candidate_id") or "")
        expected_affiliate_url = eligible_candidate_destinations.get(candidate_id)
        if expected_affiliate_url and pin.get("destination_url") == expected_affiliate_url:
            continue
        pin_id = urllib.parse.quote(str(pin["id"]), safe="")
        changed = db(
            "pinterest_pins", "PATCH",
            {
                "pin_type": "informational",
                "destination_url": None,
                "image_url": None,
                "creative_angle": "Informational checklist — product photos and retailer links deferred",
            },
            "id=eq." + pin_id + "&status=eq.draft&pin_type=eq.commercial&agent_generated=eq.true",
        )
        if changed:
            if candidate_id:
                repaired += 1
            else:
                topic_repaired += 1


    result = {
        "candidates_checked": len(candidates),
        "legacy_pins_repaired": repaired,
        "legacy_topic_drafts_repaired": topic_repaired,
        "candidate_statuses_reset": candidates_reset,
        "verified_candidates_skipped": skipped_verified,
    }
    if repaired or topic_repaired or candidates_reset:
        print(f"[{now()}] Repaired legacy commercial drafts: {result}")
    return result



def refresh_legacy_informational_topic_drafts() -> dict:
    """Replace old generic save-first copy with current market-specific Pin formats."""
    from zoneinfo import ZoneInfo

    rows = db(
        "pinterest_pins", "GET", None,
        "select=id,title,creative_angle,board_name,opportunity_id"
        "&agent_generated=eq.true&pin_type=eq.informational&status=eq.draft"
        "&manual_upload_copied_at=is.null&limit=1000",
    ) or []
    legacy_rows = [
        row for row in rows
        if str(row.get("title") or "").casefold().startswith(
            ("what to check before buying", "what to know before buying")
        )
        or str(row.get("creative_angle") or "").casefold().startswith("buying checklist")
    ]
    if not legacy_rows:
        return {"legacy_drafts_checked": len(rows), "legacy_drafts_refreshed": 0}

    opportunity_ids = sorted({
        str(row.get("opportunity_id"))
        for row in legacy_rows if row.get("opportunity_id")
    })
    if not opportunity_ids:
        return {"legacy_drafts_checked": len(rows), "legacy_drafts_refreshed": 0}

    opportunities = db(
        "agent_opportunities", "GET", None,
        "select=id,opportunity_title,niche,evidence&limit=1000",
    ) or []
    opportunity_by_id = {str(item.get("id")): item for item in opportunities}
    local_today = datetime.now(ZoneInfo(os.getenv("JRC_TIMEZONE", "America/Denver"))).date().isoformat()
    refreshed = 0
    skipped = 0

    for opportunity_id in opportunity_ids:
        opportunity = opportunity_by_id.get(opportunity_id)
        group = [row for row in legacy_rows if str(row.get("opportunity_id") or "") == opportunity_id]
        if not opportunity or not opportunity.get("opportunity_title"):
            skipped += len(group)
            continue

        related_searches = []
        for evidence_item in opportunity.get("evidence") or []:
            if not isinstance(evidence_item, dict):
                continue
            record_type = (evidence_item.get("metadata") or {}).get("record_type")
            if record_type in {"pinterest_category_related_search", "pinterest_featured_related_search"}:
                related = str(evidence_item.get("headline") or "").strip()
                if related and related.casefold() not in {value.casefold() for value in related_searches}:
                    related_searches.append(related)

        feedback = db(
            "agent_decision_feedback", "GET", None,
            "select=reason_category,opportunity_title_snapshot&opportunity_id=eq."
            + urllib.parse.quote(opportunity_id, safe="") + "&limit=100",
        ) or []
        drafts = build_daily_topic_pin_drafts(
            opportunity["opportunity_title"],
            related_searches=related_searches,
            max_drafts=min(5, len(group)),
            production_date=local_today,
            exclude_titles=set(),
            feedback=feedback,
        )
        if not drafts:
            skipped += len(group)
            continue

        board_name = board_for_topic(
            " ".join((opportunity["opportunity_title"], opportunity.get("niche") or ""))
        )[:50]
        for pin, draft in zip(group, drafts):
            pin_id = urllib.parse.quote(str(pin["id"]), safe="")
            changed = db(
                "pinterest_pins", "PATCH",
                {
                    "title": draft["title"],
                    "description": draft["description"],
                    "creative_angle": draft["creative_angle"],
                    "keywords": draft["keywords"],
                    "board_name": board_name,
                    "pin_type": "informational",
                    "destination_url": None,
                    "image_url": None,
                },
                "id=eq." + pin_id + "&status=eq.draft&manual_upload_copied_at=is.null",
            )
            if changed:
                refreshed += 1
        skipped += max(0, len(group) - len(drafts))

    result = {
        "legacy_drafts_checked": len(rows),
        "legacy_drafts_found": len(legacy_rows),
        "legacy_drafts_refreshed": refreshed,
        "legacy_drafts_skipped": skipped,
    }
    if refreshed:
        print(f"[{now()}] Refreshed legacy save-first Pin copy and artwork: {result}")
    return result


def ensure_today_screen_trends() -> None:
    publish_if_due(get_pinterest_trends_access_token)


def main() -> None:
    load_env()
    missing = [name for name in ("SUPABASE_URL",) if not os.getenv(name)]
    if not (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")):
        missing.append("SUPABASE_SECRET_KEY")
    if missing:
        raise SystemExit("Missing required environment variables: " + ", ".join(missing))
    poll_seconds = int(os.getenv("POLL_SECONDS", "45"))
    if poll_seconds < 5 or poll_seconds > 3600:
        raise SystemExit("POLL_SECONDS must be between 5 and 3600")
    print(f"[{now()}] JRC Market Hunter worker starting")
    startup_recovery_with_retry()
    repair_legacy_commercial_drafts_until_affiliate_ready()
    refresh_legacy_informational_topic_drafts()
    last_schedule_check = 0.0
    while True:
        try:
            if time.time() - last_schedule_check >= 300:
                # A failure in one optional scheduler must not suppress the
                # remaining schedulers (especially informational Pin production).
                schedule_steps = (
                    ensure_today_screen_trends,
                    ensure_scheduled_market_scan,
                    ensure_scheduled_pinterest_trends_scan,
                    ensure_scheduled_pin_analytics_sync,
                    ensure_daily_topic_pin_generation,
                    ensure_missing_opportunity_guide_links,
                    ensure_missing_pin_render_tasks,
                    ensure_daily_pin_plan,
                    ensure_premium_pin_graphics,
                )
                for schedule_step in schedule_steps:
                    try:
                        schedule_step()
                    except Exception as exc:
                        print(f"[{now()}] Scheduler {schedule_step.__name__} failed; continuing: {exc}")
                last_schedule_check = time.time()
            worked = run_once()
            if not worked:
                time.sleep(poll_seconds)
        except KeyboardInterrupt:
            print("Stopping worker cleanly.")
            break
        except Exception as exc:
            print(f"[{now()}] Worker loop error: {exc}")
            time.sleep(30)


if __name__ == "__main__":
    main()