"""Create two review Pins for each focus guide. Your own photos are used first.

Optional photos: ~/JRC/photos/<guide-slug>-1.jpg and <guide-slug>-2.jpg
"""
import hashlib
import io
import json
import uuid
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps

import worker
from content_pipeline import is_usable_daily_pin_draft
from featured_guides import GUIDES

PHOTO_DIR = Path.home() / "JRC" / "photos"
# slug: (market, board topic, photo searches, two (title, description) pairs)
PINS = {
    "how-to-choose-sunglasses": ("sunglasses", "sunglasses", ["sunglasses"], [
        ("Sunglasses: Check the UV Label Before You Buy",
         "Darker sunglasses lenses are not automatically safer. Look for 100% UV or UV400, then check fit. Save this checklist."),
        ("How to Read Sunglasses Sizes Before Ordering Online",
         "Those numbers inside the arm tell you lens, bridge and arm size. Compare them with sunglasses that already fit you."),
    ]),
    "how-to-choose-food-storage-containers": ("food storage containers", "food storage containers",
                                              ["food container", "lunch box food", "meal prep"], [
        ("Food Storage Containers: Glass, Plastic or Steel?",
         "Each food storage material has trade-offs in weight, staining and reheating. Compare them before buying a full set."),
        ("Check These Before Buying Food Storage Containers",
         "Measure your shelf, check how the lids seal and read the freezer and microwave labels on any food storage set."),
    ]),
    "how-to-choose-a-toiletry-bag": ("toiletry bag", "toiletry bag", ["cosmetic bag", "toiletry bag", "makeup bag"], [
        ("How to Choose a Toiletry Bag That Fits Your Bottles",
         "Measure your tallest bottle before picking a toiletry bag. Compare hanging, box and pouch styles for how you travel."),
        ("Flying Soon? Toiletry Bag Tips Before You Pack",
         "A small toiletry bag is not automatically carry-on ready. Check the liquid size limit and clear bag rule before flying."),
    ]),
}


def own_photo(slug: str, number: int) -> bytes:
    for suffix in (".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"):
        path = PHOTO_DIR / f"{slug}-{number}{suffix}"
        if path.exists():
            buffer = io.BytesIO()
            ImageOps.exif_transpose(Image.open(path)).convert("RGB").save(buffer, "JPEG", quality=92)
            return buffer.getvalue()
    return b""


def photo_credit(slug: str, number: int) -> str:
    """Return the Pixabay credit if the file is still the one picked there."""
    sidecar = PHOTO_DIR / f"{slug}-{number}.credit"
    image = PHOTO_DIR / f"{slug}-{number}.jpg"
    if sidecar.exists() and image.exists():
        saved = json.loads(sidecar.read_text())
        if saved["sha256"] == hashlib.sha256(image.read_bytes()).hexdigest():
            return saved["alt_text"]
    return ""


def store_own(owner: str, pin: dict, variant: int, photo: bytes, credit: str = "") -> str:
    """Save artwork first, then swap the same file for one that uses your photo."""
    url = worker.upload_pin_asset(owner, pin, variant)
    path = f"{owner}/{pin['id']}.png"
    content = worker.render_pin_png(pin["title"], pin["creative_angle"], variant, photo)
    key = worker.os.getenv("SUPABASE_SECRET_KEY") or worker.os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    headers = {"apikey": key, "Content-Type": "image/png", "x-upsert": "true"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    base = worker.os.environ["SUPABASE_URL"].rstrip("/")
    request = worker.urllib.request.Request(f"{base}/storage/v1/object/jrc-pins/{path}",
                                            data=content, headers=headers, method="POST")
    with worker.urllib.request.urlopen(request, timeout=40) as response:
        response.read()
    worker.db("media_assets", "PATCH",
              {"alt_text": credit or f"JRC Finds original Pin artwork v3: photo taken by JRC for {pin['title']}"},
              "bucket=eq.jrc-pins&storage_path=eq." + worker.urllib.parse.quote(path, safe=""))
    return url


def draft_for(market: str, title: str, description: str) -> dict:
    return {"title": title, "description": description, "creative_angle": f"Buying tips — {market}",
            "keywords": [market, f"how to choose {market}"]}


def main() -> None:
    worker.load_env()
    position = 0
    for guide in GUIDES:
        if guide["slug"] not in PINS:
            continue
        market, board_topic, searches, copies = PINS[guide["slug"]]
        owner = str(uuid.uuid5(uuid.NAMESPACE_URL, "jrc-focus:" + guide["slug"]))
        for number, (title, description) in enumerate(copies, start=1):
            position += 1
            draft = draft_for(market, title, description)
            assert is_usable_daily_pin_draft(draft), title
            found = worker.db("pinterest_pins", "GET", None,
                              "select=id,status&title=eq." + worker.urllib.parse.quote(title, safe="")) or []
            if found and found[0]["status"] != "draft":
                continue
            row = {**draft, "status": "draft", "pin_type": "informational", "agent_generated": True,
                   "destination_url": worker.jrc_guide_url(guide["slug"]),
                   "board_name": worker.board_for_topic(board_topic)[:50],
                   "planned_publish_date": date.today().isoformat(),
                   "daily_slot": "informational", "daily_slot_position": position}
            if found:
                pin_id = found[0]["id"]
                worker.db("pinterest_pins", "PATCH", row, f"id=eq.{pin_id}&status=eq.draft")
            else:
                pin_id = worker.db("pinterest_pins", "POST", row)[0]["id"]
            pin = {**row, "id": pin_id}
            photo = own_photo(guide["slug"], number)
            if photo:
                url = store_own(owner, pin, number, photo, photo_credit(guide["slug"], number))
                source = "your chosen photo"
            else:
                media = worker.db("media_assets", "GET", None, "select=alt_text&bucket=eq.jrc-pins&storage_path=eq."
                                  + worker.urllib.parse.quote(f"{owner}/{pin_id}.png", safe="")) or []
                if media and str(media[0].get("alt_text")).startswith("Photo:"):
                    print(f"{title}  [left as is]")
                    continue
                url, source = worker.upload_pin_asset(owner, pin, number), "artwork"
            worker.db("pinterest_pins", "PATCH", {"image_url": url}, f"id=eq.{pin_id}&status=eq.draft")
            print(f"{title}  [{source}]")


if __name__ == "__main__":
    main()
