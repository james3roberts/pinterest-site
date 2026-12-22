#!/usr/bin/env python3
"""Read-only Phase 1 acceptance report for JRC Market Hunter."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import worker
from content_pipeline import is_usable_daily_pin_draft
from openverse_images import has_verified_photo_provenance
from daily_topic_strategy import choose_active_topics, normalize_market_family


def _rows(table: str, query: str, limit: int = 20000) -> list[dict]:
    return worker.db_all(table, query, max_rows=limit)


def _is_recent(value: str, since: datetime) -> bool:
    try:
        parsed = datetime.fromisoformat(str(value or "").replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc) >= since
    except (TypeError, ValueError):
        return False


def collect() -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    opportunities = _rows(
        "agent_opportunities",
        "select=id,opportunity_title,niche,status,score,score_explanation,last_seen_at"
        "&status=in.(discovered,approved)",
    )
    all_opportunities = _rows(
        "agent_opportunities",
        "select=id,opportunity_title,niche,status",
    )
    pins = _rows(
        "pinterest_pins",
        "select=id,title,description,creative_angle,keywords,image_url,destination_url,article_id,"
        "status,pin_type,daily_slot,opportunity_id,board_name,created_at,"
        "manual_upload_copied_at,manual_published_at,manual_pinterest_url,published_at,pinterest_pin_id"
        "&agent_generated=eq.true",
    )
    guides = _rows(
        "articles",
        "select=id,slug,status,opportunity_id&agent_generated=eq.true",
    )
    analytics = _rows(
        "pinterest_pin_analytics",
        "select=pin_id,period_end,metrics,fetched_at",
    )
    media = _rows(
        "media_assets",
        "select=storage_path,public_url,alt_text&bucket=eq.jrc-pins",
        limit=50000,
    )
    tasks = _rows(
        "agent_tasks",
        "select=id,task_type,status,created_at,error_message,result"
        "&task_type=in.(pinterest_trends_scan,topic_pin_drafts,pin_render,pin_analytics_sync,manual_pin_analytics)"
        "&order=created_at.desc&limit=40",
        limit=100,
    )
    active = choose_active_topics(
        opportunities, pins, analytics, max_topics=500,
        family_pin_limit=worker.topic_pin_limit(),
        family_opportunities=all_opportunities,
    )
    recent_pins = [pin for pin in pins if _is_recent(pin.get("created_at"), since)]
    recent_drafts = [
        pin for pin in recent_pins
        if pin.get("status") == "draft"
        and str(pin.get("daily_slot") or pin.get("pin_type") or "").casefold() == "informational"
    ]
    quality_pass = [pin for pin in recent_drafts if is_usable_daily_pin_draft(pin)]
    published = [pin for pin in pins if pin.get("status") in {"published", "manual_published"}]
    manual_published = [pin for pin in pins if pin.get("status") == "manual_published"]
    analytics_pin_ids = {str(row.get("pin_id") or "") for row in analytics if row.get("pin_id")}
    manual_analytics = [
        row for row in analytics
        if (row.get("metrics") or {}).get("jrc_source") == "manual"
    ]
    published_missing_pin_id = [
        pin for pin in published if not str(pin.get("pinterest_pin_id") or "").strip()
    ]
    analytics_since = datetime.now(timezone.utc) - timedelta(days=90)
    published_missing_analytics = [
        pin for pin in published
        if str(pin.get("pinterest_pin_id") or "").strip()
        and str(pin.get("id") or "") not in analytics_pin_ids
        and (
            _is_recent(pin.get("published_at"), analytics_since)
            or _is_recent(pin.get("manual_published_at"), analytics_since)
        )
    ]
    media_photos = [row for row in media if has_verified_photo_provenance(row.get("alt_text"))]
    media_illustrations = [row for row in media if "original Pin artwork" in str(row.get("alt_text") or "")]
    verified_photo_urls = {
        str(row.get("public_url") or "").strip()
        for row in media_photos if str(row.get("public_url") or "").strip()
    }
    approved_image_urls = verified_photo_urls | {
        str(row.get("public_url") or "").strip()
        for row in media_illustrations if str(row.get("public_url") or "").strip()
    }
    recent_photo_drafts = [
        pin for pin in recent_drafts
        if str(pin.get("image_url") or "").strip() in verified_photo_urls
    ]
    recent_drafts_missing_photo = [
        pin for pin in recent_drafts
        if str(pin.get("image_url") or "").strip() not in approved_image_urls
    ]
    artwork_and_copy_pass = [
        pin for pin in recent_drafts
        if str(pin.get("image_url") or "").strip() in approved_image_urls
        and is_usable_daily_pin_draft(pin)
    ]
    guides_by_id = {str(row.get("id") or ""): row for row in guides if row.get("id")}
    recent_drafts_with_published_guide = [
        pin for pin in recent_drafts
        if (guide := guides_by_id.get(str(pin.get("article_id") or "")))
        and guide.get("status") == "published"
        and str(pin.get("destination_url") or "").strip() == worker.jrc_guide_url(guide.get("slug") or "")
    ]
    recent_drafts_missing_valid_guide = [
        pin for pin in recent_drafts if pin not in recent_drafts_with_published_guide
    ]
    opportunities_by_id = {str(row.get("id") or ""): row for row in all_opportunities if row.get("id")}
    guide_link_diagnostic = {
        "missing_article_id": 0,
        "article_not_found": 0,
        "article_not_published": 0,
        "article_url_mismatch": 0,
        "missing_opportunity_id": 0,
        "opportunity_unapproved_without_guide": 0,
        "custom_destination_preserved": 0,
        "other": 0,
    }
    for pin in recent_drafts_missing_valid_guide:
        article_id = str(pin.get("article_id") or "").strip()
        destination = str(pin.get("destination_url") or "").strip()
        opportunity_id = str(pin.get("opportunity_id") or "").strip()
        guide = guides_by_id.get(article_id) if article_id else None
        if destination and not destination.startswith(worker.jrc_guide_url("")):
            reason = "custom_destination_preserved"
        elif not article_id:
            if not opportunity_id:
                reason = "missing_opportunity_id"
            else:
                opportunity = opportunities_by_id.get(opportunity_id)
                if opportunity and opportunity.get("status") != "approved" and not any(
                    row.get("opportunity_id") == opportunity_id and row.get("status") == "published"
                    for row in guides
                ):
                    reason = "opportunity_unapproved_without_guide"
                else:
                    reason = "missing_article_id"
        elif not guide:
            reason = "article_not_found"
        elif guide.get("status") != "published":
            reason = "article_not_published"
        elif destination != worker.jrc_guide_url(guide.get("slug") or ""):
            reason = "article_url_mismatch"
        else:
            reason = "other"
        guide_link_diagnostic[reason] += 1
    boards = sorted({str(pin.get("board_name") or "").strip() for pin in pins if str(pin.get("board_name") or "").strip()})
    return {
        "opportunities": opportunities, "pins": pins, "analytics": analytics,
        "media": media, "guides": guides, "tasks": tasks, "active": active,
        "recent_pins": recent_pins, "recent_drafts": recent_drafts,
        "quality_pass": quality_pass, "published": published,
        "manual_published": manual_published, "analytics_pin_ids": analytics_pin_ids,
        "manual_analytics": manual_analytics,
        "published_missing_pin_id": published_missing_pin_id,
        "published_missing_analytics": published_missing_analytics,
        "media_photos": media_photos, "media_illustrations": media_illustrations,
        "recent_photo_drafts": recent_photo_drafts,
        "recent_drafts_missing_photo": recent_drafts_missing_photo,
        "artwork_and_copy_pass": artwork_and_copy_pass,
        "recent_drafts_with_published_guide": recent_drafts_with_published_guide,
        "recent_drafts_missing_valid_guide": recent_drafts_missing_valid_guide,
        "guide_link_diagnostic": guide_link_diagnostic,
        "boards": boards,
    }


def main() -> int:
    worker.load_env()
    report = collect()
    pins = report["pins"]
    counts = {}
    for pin in pins:
        status = str(pin.get("status") or "unknown")
        counts[status] = counts.get(status, 0) + 1

    print("JRC MARKET HUNTER — PHASE 1 ACCEPTANCE REPORT")
    print("READ ONLY — no Pins, approvals, tasks, boards, or database rows are changed.")
    print("\nMARKET SELECTOR")
    print(f"  Active opportunities: {len(report['opportunities'])}")
    print(f"  Eligible product families in rotation: {len({normalize_market_family(row.get('topic') or '', row.get('niche') or '') for row in report['active']})}")
    for item in report["active"][:15]:
        momentum = item.get("pinterest_category_outbound_click_mom_pct")
        signal = f"Pinterest outbound-click MoM {momentum:+.1f}%" if momentum is not None else "no Pinterest click signal"
        print(f"  - {item['topic']} | score {item['combined_score']:.1f} | {signal}")

    print("\nPIN QUEUE")
    print("  " + " | ".join(f"{status}: {counts.get(status, 0)}" for status in (
        "draft", "ready", "queued", "publishing", "published", "manual_published", "rejected", "publish_failed", "publish_unknown"
    )))
    print(f"  Board names assigned across generated Pins: {len(report['boards'])}")
    print(f"  New drafts in last 7 days: {len(report['recent_drafts'])}")
    print(f"  New drafts passing deterministic quality gate: {len(report['quality_pass'])}")
    print(f"  New drafts held by copy quality gate: {len(report['recent_drafts']) - len(report['quality_pass'])}")
    print(f"  Recent drafts with verified licensed photos: {len(report['recent_photo_drafts'])}")
    print(f"  Recent drafts without approved artwork: {len(report['recent_drafts_missing_photo'])}")
    print(f"  Recent drafts passing copy and artwork gates: {len(report['artwork_and_copy_pass'])}")
    print(f"  Agent-generated public guides: {len(report['guides'])}")
    print(f"  Recent drafts linked to their published JRC guide: {len(report['recent_drafts_with_published_guide'])}")
    print(f"  Recent drafts missing a valid published guide link: {len(report['recent_drafts_missing_valid_guide'])}")
    if report["recent_drafts_missing_valid_guide"]:
        print("  Missing guide-link breakdown:")
        for reason, count in report["guide_link_diagnostic"].items():
            if count:
                print(f"    - {reason.replace('_', ' ')}: {count}")
    print("  Note: passing these gates makes a draft eligible for human review; it does not auto-approve it.")

    print("\nIMAGE PROVENANCE")
    print(f"  Licensed Openverse photo assets: {len(report['media_photos'])}")
    print(f"  Original vector illustration assets: {len(report['media_illustrations'])}")
    print(f"  Total Pin media assets: {len(report['media'])}")

    print("\nMANUAL PUBLISHING AND ANALYTICS")
    print(f"  Published Pins recorded: {len(report['published'])}")
    print(f"  Manual uploads recorded: {len(report['manual_published'])}")
    missing_id = sum(1 for pin in report["manual_published"] if not pin.get("pinterest_pin_id"))
    print(f"  Manual uploads missing Pinterest Pin ID: {missing_id}")
    print(f"  All published Pins missing Pinterest Pin ID: {len(report['published_missing_pin_id'])}")
    print(f"  Published Pins awaiting first analytics snapshot: {len(report['published_missing_analytics'])}")
    print(f"  Pins with analytics snapshots: {len(report['analytics_pin_ids'])}")
    print(f"  Analytics snapshots stored: {len(report['analytics'])}")
    print(f"  Manually entered analytics snapshots: {len(report['manual_analytics'])}")

    print("\nRECENT PIPELINE TASKS")
    for task in report["tasks"][:12]:
        detail = str(task.get("error_message") or "").strip()
        suffix = f" — {detail[:180]}" if detail else ""
        print(f"  - {task.get('task_type')} [{task.get('status')}] {task.get('created_at')}{suffix}")

    print("\nAUTH CONFIGURATION (presence only)")
    for key in (
        "PINTEREST_CLIENT_ID", "PINTEREST_CLIENT_SECRET",
        "PINTEREST_TRENDS_ACCESS_TOKEN", "PINTEREST_ANALYTICS_ACCESS_TOKEN",
        "PINTEREST_ACCESS_TOKEN", "PINTEREST_REFRESH_TOKEN",
    ):
        print(f"  {key}: {'configured' if os.getenv(key, '').strip() else 'not configured'}")
    print("  Pin rendering: licensed photos are optional; original JRC artwork is the fallback.")
    print("\nAcceptance report complete. Run unit tests and production preflight separately in the final verification batch.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Phase 1 acceptance report failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
