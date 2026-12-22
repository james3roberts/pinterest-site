"""One-off: fix motorcycle gear drafts and guides, and add photos to artwork drafts."""
import os
import sys
import urllib.parse

import worker
from article_pipeline import build_article_draft
from content_pipeline import is_riding_gear

LIMIT = 40  # photo swaps per run, to stay well inside the Pixabay hourly limit


def main() -> None:
    worker.load_env()
    have_key = bool(os.getenv("PIXABAY_API_KEY", "").strip())
    pins = worker.db("pinterest_pins", "GET", None,
        "select=id,title,creative_angle,image_url,product_candidate_id,opportunity_id"
        "&agent_generated=eq.true&pin_type=eq.informational&status=eq.draft"
        "&image_url=not.is.null&order=created_at.desc&limit=1000") or []
    fixed = photos = skipped = 0
    for index, pin in enumerate(pins):
        owner = pin.get("product_candidate_id") or pin.get("opportunity_id")
        if not owner:
            continue
        gear = is_riding_gear(pin["title"])
        if not gear:
            if not have_key or photos >= LIMIT:
                continue
            path = urllib.parse.quote(f"{owner}/{pin['id']}.png", safe="")
            media = worker.db("media_assets", "GET", None,
                f"select=alt_text&bucket=eq.jrc-pins&storage_path=eq.{path}&limit=1")
            if not media or not str(media[0].get("alt_text")).startswith("JRC Finds original"):
                continue
        try:
            url = worker.upload_pin_asset(str(owner), pin, index, allow_photo=True, require_photo=not gear)
        except Exception as exc:
            skipped += 1
            print(f"Kept current image for {pin['title']!r}: {exc}", file=sys.stderr)
            continue
        if url != pin["image_url"]:
            worker.db("pinterest_pins", "PATCH", {"image_url": url}, f"id=eq.{pin['id']}&status=eq.draft")
        fixed += gear
        photos += not gear

    guides = 0
    for row in worker.db("articles", "GET", None, "select=id,title&agent_generated=eq.true&limit=1000") or []:
        if is_riding_gear(row["title"]):
            topic = row["title"].removeprefix("How to Choose ").removesuffix(": A Practical Buying Guide")
            content = build_article_draft(topic, row["id"])["content"]
            worker.db("articles", "PATCH", {"content": content}, f"id=eq.{row['id']}")
            guides += 1
    print(f"Motorcycle gear Pins redrawn: {fixed}. Guides fixed: {guides}. "
          f"Artwork replaced with photos: {photos}. Left as artwork: {skipped}.")


if __name__ == "__main__":
    main()
