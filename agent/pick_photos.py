"""Show numbered Pixabay candidates and save the ones you choose."""
import hashlib
import io
import json
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageOps

import pixabay_images
import worker
from make_focus_pins import PHOTO_DIR, PINS


def main() -> None:
    worker.load_env()
    key = os.environ["PIXABAY_API_KEY"].strip()
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    for slug, (market, _, searches, _) in PINS.items():
        hits = {h["pageURL"]: h for q in searches for h in pixabay_images._search(q, key)[:8]}
        shown, thumbs = [], []
        for hit in list(hits.values())[:12]:
            try:
                raw = pixabay_images._get(hit["webformatURL"], 8 * 1024 * 1024)
                thumbs.append(ImageOps.pad(Image.open(io.BytesIO(raw)).convert("RGB"), (400, 300), color="white"))
                shown.append(hit)
            except Exception as exc:
                print(f"  skipped one: {exc}")
        if not shown:
            print(f"No candidates for {market}.")
            continue
        sheet = Image.new("RGB", (1600, 300 * ((len(shown) + 3) // 4)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, thumb in enumerate(thumbs):
            x, y = 400 * (i % 4), 300 * (i // 4)
            sheet.paste(thumb, (x, y))
            draw.rectangle((x, y, x + 70, y + 60), fill="black")
            draw.text((x + 14, y + 6), str(i + 1), fill="white", font=ImageFont.load_default(size=42))
        path = PHOTO_DIR / f"choices-{slug}.png"
        sheet.save(path)
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        answer = input(f"{market}: type up to two numbers, like 3 7 (Enter to skip): ")
        picks = [int(n) for n in answer.replace(",", " ").split() if n.isdigit() and 0 < int(n) <= len(shown)]
        for number, pick in enumerate(picks[:2], start=1):
            hit = shown[pick - 1]
            raw = pixabay_images._get(hit["largeImageURL"], 8 * 1024 * 1024)
            (PHOTO_DIR / f"{slug}-{number}.jpg").write_bytes(raw)
            (PHOTO_DIR / f"{slug}-{number}.credit").write_text(json.dumps({
                "sha256": hashlib.sha256(raw).hexdigest(),
                "alt_text": f"Photo: {str(hit.get('tags', market)).replace(';', ',')} by {str(hit.get('user', 'Unknown')).replace(';', ',')} "
                       f"(Pixabay; {pixabay_images.LICENSE_URL}); source {hit['pageURL']}; image {hit['largeImageURL']}",
            }))


if __name__ == "__main__":
    main()
