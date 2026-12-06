#!/usr/bin/env python3
"""JRC Agent local worker — free, restartable market-signal collector.

This first worker deliberately uses public RSS trend signals and transparent
heuristics. It does not claim to predict sales or publish Pins. Later modules
can add local Ollama enrichment, affiliate catalog research, and image creation.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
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
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    url = f"{base}/rest/v1/{table}" + (f"?{query}" if query else "")
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Prefer": "return=representation",
    }
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        **headers, "Content-Type": "application/json"
    }, method=method)
    with urllib.request.urlopen(req, timeout=25) as response:
        raw = response.read()
        return json.loads(raw) if raw else None


COMMERCIAL_WORDS = {
    "gift": 12, "best": 8, "review": 10, "buy": 12, "price": 10,
    "sale": 10, "deal": 10, "home": 5, "kitchen": 8, "beauty": 8,
    "fashion": 8, "pet": 7, "tool": 9, "winter": 7, "jacket": 9,
    "shoes": 8, "organizer": 8, "storage": 7, "skincare": 8,
    "vacuum": 8, "coffee": 6, "mixer": 8, "travel": 5,
}
INFORMATION_WORDS = {"how", "why", "ideas", "tips", "guide", "tutorial", "meaning"}


def score_term(term: str) -> tuple[float, str, dict]:
    words = set(re.findall(r"[a-z0-9]+", term.lower()))
    commercial = sum(weight for word, weight in COMMERCIAL_WORDS.items() if word in words)
    informational = sum(1 for word in INFORMATION_WORDS if word in words)
    # This is a transparent relevance heuristic, not a demand or sales forecast.
    score = min(88.0, 35.0 + commercial + min(informational * 2, 8))
    kind = "informational" if informational and not commercial else "evergreen"
    explanation = {
        "method": "keyword relevance heuristic v0.1",
        "commercial_keyword_points": commercial,
        "informational_keyword_points": min(informational * 2, 8),
        "limitations": "A trend mention is not proof of buyer intent, affiliate availability, or sales.",
    }
    return score, kind, explanation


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
            items.append({"title": title, "url": link, "summary": description[:900], "source": "Google Trends RSS"})
    return items


def upsert_opportunity(item: dict, run_id: str) -> None:
    title = item["title"][:240]
    score, kind, why = score_term(title)
    # Keep a stable record and refresh its last-seen timestamp.
    encoded_title = urllib.parse.quote(title, safe="")
    existing = db(
        "agent_opportunities",
        query=f"select=id,niche,opportunity_title&opportunity_title=eq.{encoded_title}&limit=1",
    )
    row = {
        "niche": "Emerging trend — needs category research",
        "opportunity_title": title,
        "opportunity_type": kind,
        "score": score,
        "score_explanation": why,
        "evidence": [{"source": item["source"], "headline": title, "summary": item["summary"], "observed_at": now()}],
        "source_urls": [item["url"]],
        "last_seen_at": now(),
    }
    if existing:
        db("agent_opportunities", "PATCH", row, f"id=eq.{existing[0]['id']}")
        opportunity_id = existing[0]["id"]
    else:
        created = db("agent_opportunities", "POST", row)
        opportunity_id = created[0]["id"]
    db("agent_research_items", "POST", {
        "run_id": run_id,
        "opportunity_id": opportunity_id,
        "source_name": item["source"],
        "source_url": item["url"],
        "headline": title,
        "summary": item["summary"],
        "metadata": {"score_explanation": why},
    })


def process_scan(task: dict) -> None:
    run = db("agent_research_runs", "POST", {
        "run_type": "market_scan",
        "status": "running",
        "started_at": now(),
        "metrics": {"task_id": task["id"], "sources_attempted": 1},
    })[0]
    try:
        signals = collect_google_trends()
        for signal in signals:
            upsert_opportunity(signal, run["id"])
        db("agent_research_runs", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "summary": f"Collected {len(signals)} public trend signals from Google Trends RSS.",
            "metrics": {"signals_collected": len(signals), "sources_attempted": 1},
        }, f"id=eq.{run['id']}")
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {"run_id": run["id"], "signals_collected": len(signals)},
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "market_scan_completed", {"run_id": run["id"], "signals": len(signals)})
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
    stale = db(
        "agent_tasks", "GET", None,
        "select=id&status=eq.in_progress&started_at=lt." +
        urllib.parse.quote(datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat(), safe=":"),
    )
    for task in stale or []:
        db("agent_tasks", "PATCH", {"status": "pending"}, f"id=eq.{task['id']}")


def run_once() -> bool:
    tasks = db(
        "agent_tasks", "GET", None,
        "select=*&status=eq.pending&task_type=eq.market_scan&order=created_at.asc&limit=1",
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
    process_scan(task)
    return True


def main() -> None:
    load_env()
    missing = [name for name in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not os.getenv(name)]
    if missing:
        raise SystemExit("Missing required environment variables: " + ", ".join(missing))
    print(f"[{now()}] JRC Market Hunter worker starting")
    recover_stale_tasks()
    while True:
        try:
            worked = run_once()
            if not worked:
                time.sleep(int(os.getenv("POLL_SECONDS", "45")))
        except KeyboardInterrupt:
            print("Stopping worker cleanly.")
            break
        except Exception as exc:
            print(f"[{now()}] Worker loop error: {exc}")
            time.sleep(30)


if __name__ == "__main__":
    main()
