#!/usr/bin/env python3
"""JRC Agent local worker — free, restartable market-signal collector.

This first worker deliberately uses public RSS trend signals and transparent
heuristics. It does not claim to predict sales or publish Pins. Later modules
can add local Ollama enrichment, affiliate catalog research, and image creation.
"""
from __future__ import annotations

import json
import io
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
    # New Supabase secret keys are opaque API keys, not JWTs. Send them
    # only in the apikey header. Legacy service_role JWTs still use both.
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not key:
        raise RuntimeError("Missing SUPABASE_SECRET_KEY (or legacy SUPABASE_SERVICE_ROLE_KEY)")
    url = f"{base}/rest/v1/{table}" + (f"?{query}" if query else "")
    headers = {
        "apikey": key,
        "Prefer": "return=representation",
    }
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        **headers, "Content-Type": "application/json"
    }, method=method)
    with urllib.request.urlopen(req, timeout=25) as response:
        raw = response.read()
        return json.loads(raw) if raw else None


# Broad consumer-product categories. These are classification hints, not a
# gate that discards research. Unmatched signals are retained as raw evidence.
NICHE_TERMS = {
    "Outdoor & Seasonal Gear": {"heated", "thermal", "insulated", "winter", "snow", "camping", "hiking", "fishing", "tent", "sleeping", "cooler", "lantern", "backpack", "outdoor", "ski", "snowboard"},
    "Beauty & Personal Care": {"beauty", "skincare", "skin", "makeup", "cosmetic", "hair", "shampoo", "serum", "fragrance", "perfume", "nail", "mascara", "lipstick", "moisturizer"},
    "Fashion & Accessories": {"fashion", "clothing", "dress", "coat", "jacket", "boots", "shoes", "sneakers", "handbag", "purse", "jewelry", "watch", "sunglasses", "jeans", "leggings"},
    "Home & Decor": {"home", "decor", "furniture", "bedding", "mattress", "curtain", "lamp", "rug", "pillow", "patio", "sofa", "couch"},
    "Kitchen & Appliances": {"kitchen", "coffee", "mixer", "blender", "fryer", "cookware", "pan", "knife", "vacuum", "espresso", "airfryer", "keurig"},
    "Pets": {"pet", "dog", "puppy", "cat", "kitten", "aquarium", "leash", "crate", "litter", "toy", "puppies", "kittens"},
    "Tools & Workwear": {"tool", "drill", "saw", "gloves", "workwear", "workboot", "hardhat", "vest", "safety", "heater", "measuring", "screwdriver"},
    "Tech & Gaming": {"headphones", "earbuds", "phone", "laptop", "tablet", "monitor", "keyboard", "mouse", "gaming", "console", "camera", "charger", "smartwatch"},
    "Fitness & Outdoors": {"fitness", "workout", "gym", "camping", "hiking", "fishing", "bike", "bicycle", "treadmill", "yoga", "luggage", "travel", "running", "weights"},
    "Organization & Cleaning": {"organizer", "storage", "cleaning", "mop", "shelf", "shelving", "container", "label", "laundry", "vacuum"},
    "Toys & Gifts": {"gift", "gifts", "toy", "toys", "boardgame", "puzzle", "craft", "hobby", "lego", "doll"},
    "Garden & Outdoor Living": {"garden", "gardening", "lawn", "grill", "bbq", "firepit", "planter", "greenhouse", "patio"},
}
COMMERCIAL_WORDS = {
    "gift": 12, "gifts": 12, "best": 8, "review": 10, "buy": 12,
    "price": 10, "sale": 10, "deal": 10, "compare": 8, "vs": 6,
    "ideas": 5, "organizer": 8, "storage": 7, "skincare": 8,
    "vacuum": 8, "coffee": 6, "mixer": 8, "jacket": 9, "boots": 8,
    "shoes": 8, "headphones": 8, "blender": 8, "luggage": 7, "heated": 9,
    "thermal": 8, "insulated": 8, "winter": 6, "camping": 7, "hiking": 6,
    "sale": 10, "discount": 9, "cheap": 7, "affordable": 7, "under": 4,
}
INFORMATION_WORDS = {"how", "why", "ideas", "tips", "guide", "tutorial", "explained"}
SEASONAL_WORDS = {"winter", "summer", "spring", "fall", "autumn", "holiday", "christmas", "halloween", "easter", "valentines", "thanksgiving", "backtoschool"}
# These words indicate that a trend may be news/event/medical rather than
# product-oriented. They lower qualification confidence; they never erase data.
NON_PRODUCT_CONTEXT_WORDS = {"score", "scores", "match", "matches", "prediction", "symptoms", "variant", "news", "election", "football", "basketball", "baseball", "soccer", "hockey", "tennis", "golf", "rugby", "cricket", "volleyball", "wrestling", "nascar", "formula", "racing", "bowl", "playoff", "playoffs", "quarterfinal", "semifinal", "championship", "touchdown", "kickoff", "coach", "stadium", "athletics"}
NON_PRODUCT_CONTEXT_PHRASES = ("where to watch", "what channel", "live stream", "live streaming", "game today", "calling today")


def score_term(term: str) -> tuple[float, str, dict, str | None]:
    words = set(re.findall(r"[a-z0-9]+", term.lower()))
    matched_niches = [
        niche for niche, terms in NICHE_TERMS.items()
        if words.intersection(terms)
    ]
    context_flags = sorted(words.intersection(NON_PRODUCT_CONTEXT_WORDS))
    context_phrases = [phrase for phrase in NON_PRODUCT_CONTEXT_PHRASES if phrase in term.lower()]
    commercial = sum(weight for word, weight in COMMERCIAL_WORDS.items() if word in words)
    informational = sum(1 for word in INFORMATION_WORDS if word in words)
    seasonal = bool(words.intersection(SEASONAL_WORDS))

    # A signal qualifies only when it has a consumer category and no strong
    # non-product context flag. Every signal is still saved as research evidence.
    qualified = bool(matched_niches) and not context_flags and not context_phrases
    score = 0.0
    if qualified:
        score = min(92.0, 30.0 + 10.0 * len(matched_niches) + commercial + min(informational * 2, 8))
    kind = "informational" if informational and not commercial else ("seasonal" if seasonal else "evergreen")
    explanation = {
        "method": "category + intent heuristic v0.3",
        "qualified": qualified,
        "matched_categories": matched_niches,
        "commercial_keyword_points": commercial,
        "informational_keyword_points": min(informational * 2, 8),
        "context_flags": context_flags,
        "context_phrases": context_phrases,
        "qualification_reason": (
            "Matched a consumer-product category."
            if qualified else (
                "Possible non-product/news context; retained for review."
                if context_flags or context_phrases else "No known consumer-product category matched; retained as an unclassified signal."
            )
        ),
        "limitations": "A trend mention is not proof of buyer intent, product demand, affiliate availability, or sales.",
    }
    return score, kind, explanation, (matched_niches[0] if qualified else None)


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


def upsert_opportunity(item: dict, run_id: str) -> bool:
    """Save every raw signal; create/update an opportunity only when qualified."""
    title = item["title"][:240]
    score, kind, why, niche = score_term(title)
    opportunity_id = None

    if niche:
        # Match the composite unique key so similarly named items in different
        # categories cannot accidentally update one another.
        encoded_title = urllib.parse.quote(title, safe="")
        encoded_niche = urllib.parse.quote(niche, safe="")
        existing = db(
            "agent_opportunities",
            query=f"select=id&niche=eq.{encoded_niche}&opportunity_title=eq.{encoded_title}&limit=1",
        )
        row = {
            "niche": niche,
            "opportunity_title": title,
            "opportunity_type": kind,
            "score": score,
            "score_explanation": why,
            "evidence": [{"source": item["source"], "headline": title, "summary": item["summary"], "observed_at": now()}],
            "source_urls": [item["url"]],
            "last_seen_at": now(),
        }
        if existing:
            opportunity_id = existing[0]["id"]
            db("agent_opportunities", "PATCH", row, f"id=eq.{opportunity_id}")
        else:
            created = db("agent_opportunities", "POST", row)
            opportunity_id = created[0]["id"]

    # Nullable opportunity_id is intentional: it preserves trends that have
    # not yet matched a known product category for future niche discovery.
    db("agent_research_items", "POST", {
        "run_id": run_id,
        "opportunity_id": opportunity_id,
        "source_name": item["source"],
        "source_url": item["url"],
        "headline": title,
        "summary": item["summary"],
        "metadata": {
            "score_explanation": why,
            "qualified": bool(niche),
            "signal_score": score,
            "category": niche or "Unclassified",
            "record_type": "raw_trend_signal",
        },
    })
    return bool(niche)


def process_scan(task: dict) -> None:
    run = db("agent_research_runs", "POST", {
        "run_type": "market_scan",
        "status": "running",
        "started_at": now(),
        "metrics": {"task_id": task["id"], "sources_attempted": 1},
    })[0]
    try:
        signals = collect_google_trends()
        qualified_count = 0
        for signal in signals:
            if upsert_opportunity(signal, run["id"]):
                qualified_count += 1
        db("agent_research_runs", "PATCH", {
            "status": "completed",
            "completed_at": now(),
            "summary": f"Saved {len(signals)} raw Google Trends signals; {qualified_count} qualified as consumer-product opportunities.",
            "metrics": {
                "signals_collected": len(signals),
                "raw_signals_saved": len(signals),
                "qualified_opportunities": qualified_count,
                "unclassified_or_context_flagged": len(signals) - qualified_count,
                "sources_attempted": 1,
            },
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


def process_product_scout(task: dict) -> None:
    """Turn an approved market opportunity into a compliant Amazon search lead.

    This intentionally does not scrape Amazon. Ratings, reviews, price, and
    delivery are verified in the Product Scout dashboard or via an authorized API.
    """
    try:
        opportunity_id = (task.get("input") or {}).get("opportunity_id")
        if not opportunity_id:
            raise ValueError("product_scout task requires input.opportunity_id")
        rows = db(
            "agent_opportunities", "GET", None,
            f"select=id,niche,opportunity_title,score&id=eq.{urllib.parse.quote(str(opportunity_id), safe='')}&limit=1",
        )
        if not rows:
            raise ValueError(f"Opportunity not found: {opportunity_id}")
        opportunity = rows[0]
        search = "https://www.amazon.com/s?" + urllib.parse.urlencode({"k": opportunity["opportunity_title"]})
        created = db("agent_product_candidates", "POST", {
            "opportunity_id": opportunity["id"],
            "product_title": opportunity["opportunity_title"],
            "marketplace": "amazon.com",
            "amazon_search_url": search,
            "status": "needs_listing_review",
            "research_notes": (
                f"Generated from {opportunity['niche']} opportunity (signal score "
                f"{opportunity['score']}). This is a search lead only. Product details, "
                "ratings, reviews, delivery, and affiliate eligibility are unverified."
            ),
        })
        candidate_id = created[0]["id"]
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {"candidate_id": candidate_id, "amazon_search_url": search, "verification_required": True},
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "product_search_lead_created", {
            "candidate_id": candidate_id, "opportunity_id": opportunity["id"]
        })
        print(f"[{now()}] Product search lead created: {opportunity['opportunity_title']}")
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
    request = urllib.request.Request(image_url, headers={"User-Agent": "JRC-Gear-Guide/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Product image exceeds the 8 MB safety limit")
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image.thumbnail((780, 820))
    return image


def render_pin_png(title: str, angle: str, variant: int, product_image_url: str = "") -> bytes:
    """Create a 2:3 JRC Pin with a real, authorized product photo."""
    from PIL import Image, ImageDraw, ImageFont

    palettes = [
        ((22, 43, 56), (232, 144, 74), (250, 246, 237)),
        ((42, 52, 78), (226, 184, 92), (250, 247, 239)),
        ((37, 67, 62), (224, 133, 102), (249, 246, 237)),
        ((67, 49, 57), (225, 163, 119), (251, 246, 239)),
        ((39, 57, 82), (125, 177, 170), (250, 247, 239)),
    ]
    dark, accent, paper = palettes[variant % len(palettes)]
    image = Image.new("RGB", (1000, 1500), paper)
    draw = ImageDraw.Draw(image)
    font_root = Path("/usr/share/fonts/truetype/dejavu")
    def font(name: str, size: int):
        try:
            return ImageFont.truetype(str(font_root / name), size)
        except OSError:
            return ImageFont.load_default()
    small = font("DejaVuSans-Bold.ttf", 24)
    kicker = font("DejaVuSans-Bold.ttf", 27)
    heading = font("DejaVuSans-Bold.ttf", 64)
    footer = font("DejaVuSans-Bold.ttf", 21)

    draw.rectangle((0, 0, 1000, 290), fill=dark)
    draw.rectangle((0, 278, 1000, 290), fill=accent)
    draw.text((72, 52), "JRC GEAR GUIDE", font=small, fill=paper)
    draw.text((72, 112), angle.upper()[:34], font=kicker, fill=accent)
    words, lines, current = title.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=heading)[2] <= 850:
            current = candidate
        else:
            if current: lines.append(current)
            current = word
    if current: lines.append(current)
    y = 180
    for line in lines[:2]:
        draw.text((72, y), line, font=heading, fill=paper)
        y += 72

    draw.rounded_rectangle((62, 330, 938, 1190), radius=32, fill=(255, 255, 255))
    if product_image_url:
        product = fetch_authorized_product_image(product_image_url)
        x = (1000 - product.width) // 2
        y_photo = 345 + (820 - product.height) // 2
        image.paste(product, (x, y_photo))
    else:
        draw.text((105, 690), "PRODUCT PHOTO REQUIRED", font=kicker, fill=dark)
        draw.text((105, 750), "Add an authorized image source", font=small, fill=dark)

    draw.rectangle((0, 1240, 1000, 1500), fill=dark)
    draw.rectangle((72, 1280, 928, 1288), fill=accent)
    draw.text((72, 1330), "COMPARE FEATURES  |  CHECK VALUE", font=footer, fill=paper)
    draw.text((72, 1385), "Independent product research by JRC", font=small, fill=accent)
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def upload_pin_asset(candidate_id: str, pin: dict, variant: int) -> str:
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not key:
        raise RuntimeError("Missing SUPABASE_SECRET_KEY (or legacy SUPABASE_SERVICE_ROLE_KEY)")
    candidate_rows = db("agent_product_candidates", "GET", None, f"select=product_image_url&id=eq.{urllib.parse.quote(str(candidate_id), safe='')}&limit=1")
    product_image_url = candidate_rows[0].get("product_image_url") if candidate_rows else ""
    if not product_image_url:
        raise ValueError("No authorized product image URL is saved for this candidate; add one before rendering Pins")
    content = render_pin_png(pin["title"], pin.get("creative_angle") or "Product guide", variant, product_image_url or "")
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
        "alt_text": f"JRC Gear Guide Pin graphic: {pin['title']}",
        "mime_type": "image/png",
        "file_size": len(content),
    }
    if existing_media:
        db("media_assets", "PATCH", media_payload, f"id=eq.{existing_media[0]['id']}")
    else:
        db("media_assets", "POST", media_payload)
    return public_url


def process_pin_render(task: dict) -> None:
    """Render draft Pin graphics locally and upload them to the JRC Storage bucket."""
    try:
        candidate_id = (task.get("input") or {}).get("candidate_id")
        if not candidate_id:
            raise ValueError("pin_render task requires input.candidate_id")
        candidates = db(
            "agent_product_candidates", "GET", None,
            f"select=id,product_title&id=eq.{urllib.parse.quote(str(candidate_id), safe='')}&limit=1",
        )
        if not candidates:
            raise ValueError(f"Product candidate not found: {candidate_id}")
        pins = db(
            "pinterest_pins", "GET", None,
            f"select=id,title,creative_angle&product_candidate_id=eq.{urllib.parse.quote(str(candidate_id), safe='')}&status=eq.draft&order=created_at.asc",
        )
        rendered = 0
        for index, pin in enumerate(pins or []):
            public_url = upload_pin_asset(candidate_id, pin, index)
            db("pinterest_pins", "PATCH", {"image_url": public_url}, f"id=eq.{pin['id']}")
            rendered += 1
        db("agent_tasks", "PATCH", {
            "status": "completed",
            "result": {"candidate_id": candidate_id, "graphics_rendered": rendered},
            "completed_at": now(),
        }, f"id=eq.{task['id']}")
        log(task["id"], "pin_graphics_rendered", {"candidate_id": candidate_id, "graphics_rendered": rendered})
        print(f"[{now()}] Rendered {rendered} Pin graphics for {candidates[0]['product_title']}")
    except Exception as exc:
        db("agent_tasks", "PATCH", {
            "status": "failed", "error_message": str(exc)[:1500], "completed_at": now()
        }, f"id=eq.{task['id']}")
        log(task["id"], "pin_render_failed", {"error": str(exc)[:1500]})
        print(f"[{now()}] Pin rendering failed: {exc}")


def run_once() -> bool:
    tasks = db(
        "agent_tasks", "GET", None,
        "select=*&status=eq.pending&task_type=in.(market_scan,product_scout,pin_render)&order=created_at.asc&limit=1",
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
    elif task["task_type"] == "product_scout":
        process_product_scout(task)
    elif task["task_type"] == "pin_render":
        process_pin_render(task)
    return True


def main() -> None:
    load_env()
    missing = [name for name in ("SUPABASE_URL",) if not os.getenv(name)]
    if not (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")):
        missing.append("SUPABASE_SECRET_KEY")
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
