#!/usr/bin/env python3
"""Read-only audit of JRC Market Hunter market selection and product-family rotation."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import worker
from daily_topic_strategy import choose_active_topics, normalize_market_family


def _as_dict(value) -> dict:
    """Normalize nullable or malformed JSON columns returned by Supabase."""
    return value if isinstance(value, dict) else {}


def collect_report(db_all, db_call, family_limit: int) -> dict:
    lookback = (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat()
    opportunities = db_all(
        "agent_opportunities",
        "select=id,opportunity_title,niche,status,score,score_explanation,evidence,last_seen_at"
        "&status=in.(discovered,approved)",
        max_rows=10000,
    )
    pins = db_all(
        "pinterest_pins",
        "select=id,opportunity_id,pin_type,status,agent_generated"
        "&agent_generated=eq.true&opportunity_id=not.is.null",
        max_rows=10000,
    )
    analytics = db_all(
        "pinterest_pin_analytics",
        "select=pin_id,metrics,period_end&period_end=gte." + lookback,
        max_rows=10000,
    )
    by_id = {str(row.get("id") or ""): row for row in opportunities}
    pin_counts: dict[str, int] = {}
    family_counts: dict[str, int] = {}
    for pin in pins:
        opportunity_id = str(pin.get("opportunity_id") or "")
        if not opportunity_id:
            continue
        pin_counts[opportunity_id] = pin_counts.get(opportunity_id, 0) + 1
        opportunity = by_id.get(opportunity_id) or {}
        family = normalize_market_family(
            str(opportunity.get("opportunity_title") or ""),
            str(opportunity.get("niche") or ""),
        )
        if family:
            family_counts[family] = family_counts.get(family, 0) + 1

    active = choose_active_topics(
        opportunities, pins, analytics, max_topics=500, family_pin_limit=family_limit
    )
    latest_scan_rows = db_call(
        "agent_research_runs", "GET", None,
        "select=id,status,created_at,summary,metrics&run_type=eq.pinterest_trends_scan"
        "&order=created_at.desc&limit=1",
    ) or []
    # The Supabase REST helper returns row collections as lists, including
    # single-row queries. Normalize the result before reading its fields.
    if isinstance(latest_scan_rows, list):
        latest_scan = latest_scan_rows[0] if latest_scan_rows else None
    elif isinstance(latest_scan_rows, dict):
        latest_scan = latest_scan_rows
    else:
        latest_scan = None
    pinterest_items = []
    if latest_scan:
        pinterest_items = db_all(
            "agent_research_items",
            "select=source_name,headline,summary,metadata,opportunity_id&run_id=eq."
            + str(latest_scan.get("id") or ""),
            max_rows=2000,
        )
    tasks = db_call(
        "agent_tasks", "GET", None,
        "select=id,task_type,status,created_at,error_message,result,input"
        "&task_type=in.(pinterest_trends_scan,topic_pin_drafts,product_scout,pin_analytics_sync)"
        "&order=created_at.desc&limit=40",
    ) or []
    return {
        "opportunities": opportunities,
        "pins": pins,
        "analytics": analytics,
        "pin_counts": pin_counts,
        "family_counts": family_counts,
        "active": active,
        "latest_scan": latest_scan,
        "pinterest_items": pinterest_items,
        "tasks": tasks,
        "family_limit": family_limit,
    }


def main() -> int:
    worker.load_env()
    report = collect_report(worker.db_all, worker.db, worker.topic_pin_limit())
    print("JRC MARKET SELECTION AUDIT — READ ONLY")
    print("No records are changed, approved, deleted, or published.")
    print(
        f"Active opportunities: {len(report['opportunities'])} | "
        f"Agent-generated Pins: {len(report['pins'])} | "
        f"Analytics snapshots: {len(report['analytics'])} | "
        f"Family production cap: {report['family_limit']}"
    )
    scout_enabled = os.getenv("ENABLE_AUTO_PRODUCT_SCOUT", "").strip().casefold() in {"1", "true", "yes", "on"}
    print(f"Automatic product scouting: {'ENABLED' if scout_enabled else 'DISABLED'} (ENABLE_AUTO_PRODUCT_SCOUT)")
    if not scout_enabled:
        print("  Note: automatic product-scout tasks are disabled; topic Pin batches are informational-only.")
    print("\nPRODUCT FAMILIES")
    if report["family_counts"]:
        for family, count in sorted(report["family_counts"].items(), key=lambda row: (-row[1], row[0])):
            status = "AT/OVER CAP" if count >= report["family_limit"] else "under cap"
            print(f"  - {family}: {count} Pins ({status})")
    else:
        print("  - No recognized product families in the current opportunity inventory.")

    print("\nCURRENT AUTOMATIC ROTATION — TOP 20")
    if not report["active"]:
        print("  - No active topics currently qualify for automatic production.")
    for index, topic in enumerate(report["active"][:20], 1):
        explanation = _as_dict(topic.get("score_explanation"))
        # The selected topic payload intentionally carries only performance data;
        # read the original opportunity for the stored Pinterest market signal.
        original = next((row for row in report["opportunities"] if str(row.get("id")) == str(topic["id"])), {})
        score_data = _as_dict(original.get("score_explanation"))
        family = normalize_market_family(topic.get("topic") or "", topic.get("niche") or "") or "unclassified"
        family_count = report["family_counts"].get(family, 0)
        sources = sorted({
            str(item.get("source") or "")
            for item in (original.get("evidence") or [])
            if isinstance(item, dict) and item.get("source")
        })
        print(
            f"  {index:02d}. score={topic['combined_score']:.1f} | "
            f"{family} {family_count}/{report['family_limit']} | "
            f"topic Pins={report['pin_counts'].get(str(topic['id']), 0)} | "
            f"own outbound clicks={topic['performance']['outbound_clicks']:.0f} | "
            f"impressions={topic['performance']['impressions']:.0f}"
        )
        print(f"      {topic['topic']}")
        print(
            "      Pinterest category outbound-click MoM="
            f"{score_data.get('pinterest_category_outbound_click_mom_pct', 'not recorded')}% | "
            "evidence count="
            f"{score_data.get('pinterest_outbound_click_evidence_count', 0)} | "
            f"sources={', '.join(sources) or 'none'}"
        )

    print("\nLATEST PINTEREST TRENDS SCAN")
    scan = report["latest_scan"]
    if scan:
        print(f"  Status: {scan.get('status')} | Created: {scan.get('created_at')}")
        print(f"  Summary: {scan.get('summary') or '(none)'}")
        metrics = _as_dict(scan.get("metrics"))
        print(
            "  Signals: "
            f"categories={metrics.get('shopping_categories', 0)}, "
            f"keywords={metrics.get('keyword_trends', 0)}, "
            f"featured topics={metrics.get('featured_topic_signals', 0)}, "
            f"qualified={metrics.get('qualified_opportunities', 0)}"
        )
        print(f"  Source errors: {metrics.get('source_errors') or 'none'}")
        print(f"  Source skips: {metrics.get('source_skips') or 'none'}")
    else:
        print("  No Pinterest Trends scan is recorded.")

    print("\nPINTEREST MARKET SIGNALS — LATEST SCAN")
    pinterest_items = report.get("pinterest_items") or []
    category_items = [
        item for item in pinterest_items
        if _as_dict(item.get("metadata")).get("record_type") == "pinterest_shopping_category"
    ]
    related_items = [
        item for item in pinterest_items
        if str(_as_dict(item.get("metadata")).get("record_type") or "").startswith("pinterest_")
        and item not in category_items
    ]
    active_rank = {str(topic.get("id")): index for index, topic in enumerate(report["active"], 1)}
    print(
        f"  Pinterest shopping categories stored: {len(category_items)} | "
        f"Pinterest related/featured/keyword records: {len(related_items)}"
    )
    if category_items:
        def category_click(item):
            metadata = _as_dict(item.get("metadata"))
            metrics = _as_dict(metadata.get("metrics"))
            outbound = _as_dict(metrics.get("OUTBOUND_CLICK"))
            value = outbound.get("pct_change_mom")
            if not isinstance(value, (int, float)):
                value = _as_dict(_as_dict(metadata.get("metrics_highlights")).get("outbound_clicks")).get("pct_change_mom")
            return value if isinstance(value, (int, float)) else float("-inf")
        print("  Top Pinterest categories by outbound-click momentum:")
        for item in sorted(category_items, key=category_click, reverse=True)[:15]:
            metadata = _as_dict(item.get("metadata"))
            metrics = _as_dict(metadata.get("metrics"))
            outbound = _as_dict(metrics.get("OUTBOUND_CLICK"))
            growth = category_click(item)
            engagement = _as_dict(metrics.get("ENGAGEMENT")).get("pct_change_mom")
            saves = _as_dict(metrics.get("SAVE")).get("pct_change_mom")
            growth_label = f"{growth:+.1f}%" if growth != float("-inf") else "not supplied"
            print(
                f"    - {item.get('headline')}: outbound clicks {growth_label}; "
                f"engagement={engagement if isinstance(engagement, (int, float)) else 'n/a'}; "
                f"saves={saves if isinstance(saves, (int, float)) else 'n/a'}"
            )
    pinterest_opportunities = []
    for opportunity in report["opportunities"]:
        evidence = opportunity.get("evidence") if isinstance(opportunity.get("evidence"), list) else []
        pinterest_evidence = [
            row for row in evidence
            if isinstance(row, dict) and str(row.get("source") or "").startswith("Pinterest")
        ]
        if pinterest_evidence:
            pinterest_opportunities.append((opportunity, pinterest_evidence))
    pinterest_opportunities.sort(
        key=lambda pair: float(_as_dict(pair[0].get("score_explanation")).get("pinterest_outbound_click_score") or 0),
        reverse=True,
    )
    print(f"  Pinterest-evidenced active opportunities: {len(pinterest_opportunities)}")
    if pinterest_opportunities:
        print("  Pinterest-evidenced opportunities (highest category-click score first):")
        for opportunity, evidence in pinterest_opportunities[:15]:
            explanation = _as_dict(opportunity.get("score_explanation"))
            rank = active_rank.get(str(opportunity.get("id")))
            rank_label = f"rotation rank #{rank}" if rank else "not in current production rotation"
            print(
                f"    - {opportunity.get('opportunity_title')} | score={opportunity.get('score')} | "
                f"category outbound-click MoM={explanation.get('pinterest_category_outbound_click_mom_pct', 'n/a')}% | "
                f"click bonus={explanation.get('pinterest_outbound_click_score', 0)} | {rank_label}"
            )
    else:
        print("  No currently active opportunity retains Pinterest evidence. Check scan-to-opportunity matching.")

    print("\nRECENT PIPELINE TASKS")
    for task in report["tasks"][:20]:
        result = task.get("result") if isinstance(task.get("result"), dict) else {}
        line = f"  - {task.get('task_type')}: {task.get('status')}"
        task_input = task.get("input") if isinstance(task.get("input"), dict) else {}
        if task.get("task_type") == "pinterest_trends_scan":
            line += f" | requested keywords={task_input.get('include_keywords', 'default/operator setting')}"
        if task.get("task_type") == "product_scout" and result:
            line += (
                f" | commercial ready={result.get('commercial_drafts_ready', 0)}"
                f" | listing review required={result.get('commercial_drafts_blocked_pending_listing_verification', False)}"
            )
        elif task.get("task_type") == "pin_analytics_sync" and result:
            line += (
                f" | snapshots={result.get('snapshots_saved', 0)}/{result.get('pins_checked', 0)}"
                f" | errors={len(result.get('errors') or [])}"
            )
        if task.get("error_message"):
            line += " | " + str(task["error_message"]).replace("\n", " ")[:180]
        print(line)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Market selection audit failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
