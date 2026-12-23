"""Premium, original vector-style Pin artwork for JRC Market Hunter.

The renderer uses Pillow only: no paid image API, retailer photography, or remote
assets. Each graphic is a 2:3 editorial layout with a topic-specific illustration.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from content_pipeline import category_checks, is_riding_gear

W, H = 1000, 1500
PALETTES = [
    {"paper": (247, 244, 236), "ink": (29, 43, 54), "accent": (198, 101, 75),
     "soft": (239, 222, 205), "panel": (255, 253, 248), "muted": (105, 111, 111)},
    {"paper": (244, 242, 232), "ink": (38, 49, 61), "accent": (174, 129, 65),
     "soft": (232, 224, 203), "panel": (255, 254, 249), "muted": (105, 111, 111)},
    {"paper": (241, 245, 239), "ink": (38, 57, 51), "accent": (181, 105, 78),
     "soft": (218, 231, 218), "panel": (253, 255, 251), "muted": (99, 112, 104)},
    {"paper": (247, 241, 237), "ink": (57, 43, 48), "accent": (174, 104, 105),
     "soft": (238, 220, 218), "panel": (255, 252, 249), "muted": (112, 101, 103)},
]

FONT_ROOTS = (
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/liberation"),
    Path("/usr/share/fonts/truetype/liberation2"),
)


def _font(size: int, bold: bool = False, serif: bool = False):
    names = []
    if serif:
        names = ["DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"]
    else:
        names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
                 "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"]
    for root in FONT_ROOTS:
        for name in names:
            try:
                return ImageFont.truetype(str(root / name), size)
            except OSError:
                pass
    return ImageFont.load_default()


def _wrap(draw, text: str, face, width: int) -> list[str]:
    lines, current = [], ""
    for word in re.sub(r"\s+", " ", str(text)).split():
        trial = f"{current} {word}".strip()
        if draw.textbbox((0, 0), trial, font=face)[2] <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _headline(title: str) -> str:
    value = re.sub(r"\s+", " ", str(title or "A smarter buying guide")).strip()
    lead = value.split(":", 1)[0].strip()
    value = lead if len(lead) >= 25 else value  # a short lead-in alone says too little
    value = re.sub(
        r"^(?:before you choose|what to check before buying|a simple|how to choose|"
        r"shopping for|questions to ask yourself about|a smarter way to compare)\s+",
        "", value, flags=re.I,
    )
    value = re.sub(r"\s+(?:checklist to save for later|checklist|to save for later)$", "", value, flags=re.I)
    value = value.strip(" .:-")
    return value[:90] or "A smarter buying guide"


def _gradient_background(image: Image.Image, top, bottom):
    draw = ImageDraw.Draw(image)
    for y in range(H):
        t = y / max(1, H - 1)
        color = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        draw.line((0, y, W, y), fill=color)


def _gift_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    # Two gift boxes with clean, dimensional ribbon details.
    draw.rounded_rectangle((250, 700, 610, 930), radius=26, fill=accent)
    draw.rectangle((405, 700, 455, 930), fill=p["panel"])
    draw.rounded_rectangle((225, 670, 635, 730), radius=18, fill=ink)
    draw.rectangle((405, 670, 455, 730), fill=soft)
    draw.ellipse((350, 625, 445, 700), outline=ink, width=18)
    draw.ellipse((425, 625, 520, 700), outline=ink, width=18)
    draw.rounded_rectangle((570, 790, 790, 940), radius=22, fill=soft)
    draw.rectangle((660, 790, 700, 940), fill=accent)
    draw.rounded_rectangle((550, 765, 810, 815), radius=15, fill=ink)
    draw.ellipse((625, 720, 690, 780), outline=accent, width=14)
    draw.ellipse((685, 720, 750, 780), outline=accent, width=14)


def _pet_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    # Cushioned pet bed and a friendly, abstract dog face.
    draw.rounded_rectangle((190, 770, 810, 945), radius=85, fill=accent)
    draw.rounded_rectangle((230, 795, 770, 910), radius=58, fill=soft)
    draw.ellipse((365, 610, 635, 850), fill=p["panel"], outline=ink, width=12)
    draw.ellipse((350, 605, 435, 730), fill=ink)
    draw.ellipse((565, 605, 650, 730), fill=ink)
    draw.ellipse((425, 705, 450, 730), fill=ink)
    draw.ellipse((550, 705, 575, 730), fill=ink)
    draw.ellipse((475, 750, 525, 785), fill=accent)
    draw.arc((450, 760, 550, 830), start=10, end=170, fill=ink, width=8)


def _bag_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((300, 650, 700, 950), radius=42, fill=accent)
    draw.rounded_rectangle((390, 565, 610, 735), radius=80, outline=ink, width=22)
    draw.rounded_rectangle((355, 710, 645, 875), radius=28, fill=soft)
    draw.line((500, 730, 500, 850), fill=ink, width=12)
    draw.ellipse((465, 770, 535, 840), fill=ink)
    draw.rounded_rectangle((220, 835, 330, 930), radius=22, fill=ink)
    draw.rounded_rectangle((670, 835, 780, 930), radius=22, fill=ink)


def _shoe_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    # Minimal side-profile sneaker with a distinct sole and lacing.
    draw.rounded_rectangle((200, 790, 805, 925), radius=58, fill=ink)
    draw.polygon([(260, 800), (350, 665), (435, 700), (510, 795), (700, 820), (770, 870), (770, 905), (230, 905)], fill=accent)
    draw.rounded_rectangle((205, 885, 810, 950), radius=28, fill=p["panel"], outline=ink, width=8)
    for i in range(4):
        x = 420 + i * 48
        draw.line((x, 750 + i * 7, x + 48, 785 + i * 4), fill=p["panel"], width=10)
    draw.line((330, 820, 700, 840), fill=soft, width=8)


def _kitchen_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((300, 700, 700, 930), radius=45, fill=accent)
    draw.rectangle((325, 700, 675, 745), fill=ink)
    draw.arc((400, 590, 600, 790), start=180, end=360, fill=ink, width=22)
    draw.line((700, 765, 825, 765), fill=ink, width=34)
    draw.ellipse((445, 790, 555, 900), fill=soft)
    draw.line((500, 805, 500, 880), fill=ink, width=10)


def _tools_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((350, 635, 650, 950), radius=55, fill=soft)
    draw.line((440, 870, 650, 650), fill=accent, width=72)
    draw.ellipse((580, 590, 760, 770), outline=ink, width=38)
    draw.ellipse((630, 640, 710, 720), fill=p["paper"])
    draw.line((385, 845, 330, 900), fill=ink, width=42)


def _tech_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((235, 620, 765, 900), radius=34, fill=ink)
    draw.rounded_rectangle((265, 650, 735, 860), radius=18, fill=soft)
    draw.polygon([(180, 915), (820, 915), (755, 965), (245, 965)], fill=accent)
    draw.ellipse((470, 740, 530, 800), fill=p["panel"])


def _home_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.line((500, 640, 500, 925), fill=ink, width=24)
    draw.ellipse((320, 590, 680, 820), fill=accent)
    draw.rounded_rectangle((360, 900, 640, 950), radius=20, fill=ink)
    draw.ellipse((430, 880, 570, 940), fill=soft)


def _generic_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((260, 690, 500, 950), radius=28, fill=accent)
    draw.rounded_rectangle((520, 740, 740, 950), radius=28, fill=soft)
    draw.rounded_rectangle((220, 660, 540, 720), radius=18, fill=ink)
    draw.rounded_rectangle((490, 710, 770, 770), radius=18, fill=ink)
    draw.line((380, 780, 380, 890), fill=p["panel"], width=18)
    draw.line((330, 835, 430, 835), fill=p["panel"], width=18)


def _garden_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((345, 820, 655, 965), radius=24, fill=accent)
    draw.polygon([(345, 850), (655, 850), (610, 965), (390, 965)], fill=soft)
    draw.line((500, 835, 500, 650), fill=ink, width=18)
    for box, start, end in [
        ((330, 625, 500, 780), 210, 35), ((500, 625, 670, 780), 145, 325),
        ((385, 700, 545, 835), 210, 30), ((455, 700, 615, 835), 150, 330),
    ]:
        draw.ellipse(box, fill=accent, outline=ink, width=8)
    draw.ellipse((465, 615, 535, 685), fill=soft, outline=ink, width=6)


def _automotive_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((190, 770, 810, 910), radius=58, fill=accent)
    draw.polygon([(300, 770), (390, 635), (645, 635), (735, 770)], fill=soft, outline=ink)
    draw.line((500, 640, 500, 770), fill=ink, width=10)
    draw.line((380, 780, 620, 780), fill=ink, width=8)
    for x in (320, 680):
        draw.ellipse((260 + (x-320), 850, 380 + (x-320), 970), fill=ink)
        draw.ellipse((292 + (x-320), 882, 348 + (x-320), 938), fill=p["panel"])
    draw.rounded_rectangle((210, 805, 280, 850), radius=15, fill=p["panel"])
    draw.rounded_rectangle((720, 805, 790, 850), radius=15, fill=p["panel"])


def _baby_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.line((315, 670, 405, 910, 720, 910), fill=ink, width=22)
    draw.line((405, 910, 330, 965), fill=ink, width=18)
    draw.line((720, 910, 770, 965), fill=ink, width=18)
    draw.rounded_rectangle((365, 625, 700, 825), radius=65, fill=accent, outline=ink, width=12)
    draw.arc((370, 545, 690, 850), start=185, end=355, fill=ink, width=18)
    draw.ellipse((360, 875, 455, 970), fill=ink)
    draw.ellipse((675, 875, 770, 970), fill=ink)
    draw.rounded_rectangle((420, 700, 645, 790), radius=35, fill=soft)


def _office_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((250, 625, 750, 895), radius=30, fill=ink)
    draw.rounded_rectangle((280, 655, 720, 850), radius=18, fill=soft)
    draw.line((500, 895, 500, 940), fill=ink, width=24)
    draw.polygon([(330, 955), (670, 955), (720, 985), (280, 985)], fill=accent)
    draw.rounded_rectangle((365, 710, 635, 790), radius=12, fill=p["panel"])
    draw.line((400, 735, 600, 735), fill=accent, width=9)
    draw.line((400, 765, 555, 765), fill=ink, width=7)
    draw.line((760, 610, 820, 770), fill=accent, width=18)
    draw.polygon([(750, 585), (790, 595), (765, 635)], fill=ink)


def _sports_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.ellipse((285, 600, 715, 970), fill=accent, outline=ink, width=16)
    draw.arc((300, 615, 700, 955), start=65, end=245, fill=soft, width=18)
    draw.arc((300, 615, 700, 955), start=245, end=65, fill=soft, width=18)
    draw.arc((350, 625, 650, 945), start=0, end=180, fill=ink, width=12)
    draw.arc((350, 625, 650, 945), start=180, end=360, fill=ink, width=12)
    draw.line((500, 615, 500, 955), fill=ink, width=10)


def _craft_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.ellipse((285, 650, 620, 970), fill=accent, outline=ink, width=12)
    for inset in (35, 75, 115):
        draw.arc((285+inset, 650+inset, 620-inset, 970-inset), 0, 300, fill=soft, width=12)
    draw.line((650, 690, 800, 900), fill=ink, width=24)
    draw.line((800, 690, 650, 900), fill=accent, width=24)
    draw.ellipse((625, 660, 685, 720), outline=ink, width=12)
    draw.ellipse((765, 660, 825, 720), outline=ink, width=12)


def _cleaning_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((345, 650, 615, 955), radius=38, fill=accent, outline=ink, width=10)
    draw.rounded_rectangle((405, 585, 555, 675), radius=22, fill=ink)
    draw.line((480, 585, 480, 535), fill=ink, width=22)
    draw.line((480, 545, 610, 545), fill=ink, width=22)
    draw.rounded_rectangle((390, 760, 570, 850), radius=20, fill=soft)
    draw.line((700, 700, 820, 940), fill=ink, width=28)
    draw.rounded_rectangle((665, 660, 760, 730), radius=20, fill=accent)


def _personal_care_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    # Editorial still-life: a toothpaste tube, toothbrush, and grooming bottle.
    draw.rounded_rectangle((300, 690, 485, 960), radius=32, fill=soft, outline=ink, width=10)
    draw.polygon([(300, 690), (485, 690), (465, 625), (320, 625)], fill=accent, outline=ink)
    draw.rounded_rectangle((350, 590, 435, 635), radius=12, fill=ink)
    draw.rounded_rectangle((520, 770, 760, 825), radius=24, fill=accent, outline=ink, width=8)
    draw.line((560, 785, 560, 810), fill=p["panel"], width=8)
    draw.line((600, 785, 600, 810), fill=p["panel"], width=8)
    draw.line((640, 785, 640, 810), fill=p["panel"], width=8)
    draw.line((760, 798, 820, 798), fill=ink, width=14)
    draw.rounded_rectangle((585, 620, 735, 760), radius=24, fill=p["panel"], outline=ink, width=8)
    draw.rectangle((625, 580, 695, 625), fill=ink)


def _household_essentials_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    # Editorial still-life: paper roll, folded towel, sponge, and storage bag.
    draw.rounded_rectangle((285, 700, 475, 940), radius=28, fill=p["panel"], outline=ink, width=10)
    draw.ellipse((325, 675, 435, 745), fill=soft, outline=ink, width=8)
    draw.ellipse((355, 695, 405, 725), fill=p["paper"], outline=ink, width=6)
    draw.rounded_rectangle((520, 790, 785, 930), radius=24, fill=accent, outline=ink, width=8)
    for y in (830, 870):
        draw.line((555, y, 750, y), fill=soft, width=8)
    draw.rounded_rectangle((540, 610, 700, 745), radius=28, fill=soft, outline=ink, width=8)
    draw.line((570, 650, 670, 650), fill=ink, width=7)
    draw.line((570, 685, 670, 685), fill=ink, width=7)
    draw.polygon([(735, 635), (820, 660), (800, 760), (715, 735)], fill=p["panel"], outline=ink)


def _music_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.ellipse((330, 745, 610, 990), fill=accent, outline=ink, width=12)
    draw.ellipse((430, 690, 690, 910), fill=soft, outline=ink, width=12)
    draw.polygon([(500, 760), (570, 560), (630, 575), (600, 800)], fill=ink)
    draw.rounded_rectangle((565, 535, 690, 600), radius=18, fill=accent, outline=ink, width=8)
    draw.ellipse((470, 810, 540, 880), fill=ink)
    for x in (590, 610, 630):
        draw.line((x, 570, x-45, 850), fill=p["panel"], width=4)


def _camping_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.polygon([(190, 930), (500, 620), (810, 930)], fill=accent, outline=ink)
    draw.polygon([(500, 620), (810, 930), (500, 930)], fill=soft, outline=ink)
    draw.line((500, 620, 500, 935), fill=ink, width=12)
    draw.polygon([(440, 930), (500, 785), (565, 930)], fill=p["panel"])
    draw.line((220, 950, 780, 950), fill=ink, width=10)
    draw.ellipse((730, 625, 810, 705), fill=soft, outline=ink, width=8)


def _beauty_art(draw, p):
    ink, accent, soft = p["ink"], p["accent"], p["soft"]
    draw.rounded_rectangle((360, 670, 640, 960), radius=42, fill=accent, outline=ink, width=10)
    draw.rounded_rectangle((425, 600, 575, 690), radius=18, fill=ink)
    draw.rounded_rectangle((405, 770, 595, 860), radius=18, fill=soft)
    draw.ellipse((465, 795, 535, 865), outline=ink, width=8)
    draw.rounded_rectangle((675, 700, 790, 950), radius=32, fill=p["panel"], outline=ink, width=8)
    draw.rectangle((710, 655, 755, 705), fill=accent)


def _illustration(draw, title: str, p, variant: int):
    value = title.casefold()
    if is_riding_gear(value):
        fn = _generic_art
    elif any(w in value for w in ("gift", "gifts", "present", "stocking")):
        fn = _gift_art
    elif any(w in value for w in ("dog", "cat", "pet", "puppy", "kitten", "aquarium", "bird")):
        fn = _pet_art
    elif any(w in value for w in ("garden", "gardening", "plant", "patio", "lawn", "seed", "planter")):
        fn = _garden_art
    elif any(w in value for w in ("automotive", "car accessory", "car accessories", "dashcam", "vehicle", "motorcycle", "tire")):
        fn = _automotive_art
    elif any(w in value for w in ("baby", "stroller", "diaper", "crib", "toddler", "kids")):
        fn = _baby_art
    elif any(w in value for w in ("office", "school", "stationery", "notebook", "calculator", "desk", "pen")):
        fn = _office_art
    elif any(w in value for w in ("sports", "soccer", "basketball", "tennis", "golf", "pickleball", "fitness", "gym", "workout")):
        fn = _sports_art
    elif any(w in value for w in ("craft", "sewing", "crochet", "knitting", "beads", "stickers", "scrapbook")):
        fn = _craft_art
    elif any(w in value for w in ("cleaning", "laundry", "vacuum", "mop", "broom", "detergent", "microfiber")):
        fn = _cleaning_art
    elif any(w in value for w in ("guitar", "piano", "drum", "instrument", "music", "ukulele")):
        fn = _music_art
    elif any(w in value for w in ("camping", "tent", "sleeping bag", "hiking", "fishing", "kayak")):
        fn = _camping_art
    elif any(w in value for w in ("toothpaste", "toothbrush", "oral care", "dental care", "deodorant", "razor", "shaving", "toiletries", "personal hygiene", "body wash", "mouthwash", "floss")):
        fn = _personal_care_art
    elif any(w in value for w in ("paper towel", "paper towels", "toilet paper", "tissues", "trash bag", "trash bags", "garbage bag", "sponge", "sponges", "dish soap", "household consumables")):
        fn = _household_essentials_art
    elif any(w in value for w in ("beauty", "skincare", "makeup", "hair care", "shampoo", "serum", "cosmetic")):
        fn = _beauty_art
    elif any(w in value for w in ("bag", "backpack", "luggage", "organizer", "travel")):
        fn = _bag_art
    elif any(w in value for w in ("shoe", "shoes", "boot", "sneaker")):
        fn = _shoe_art
    elif any(w in value for w in ("kitchen", "blender", "cookware", "coffee maker")):
        fn = _kitchen_art
    elif any(w in value for w in ("tool", "drill", "saw", "workwear")):
        fn = _tools_art
    elif any(w in value for w in ("phone", "laptop", "headphone", "earbud", "keyboard", "tech")):
        fn = _tech_art
    elif any(w in value for w in ("home", "lamp", "storage", "furniture", "bedding")):
        fn = _home_art
    else:
        fn = _generic_art
    fn(draw, p)
    # Small editorial sparkles give the illustration a designed, finished feel.
    for x, y, r in ((170, 690, 13), (830, 690, 10), (185, 900, 8), (815, 900, 14)):
        draw.ellipse((x-r, y-r, x+r, y+r), fill=p["accent"])
    draw.arc((115, 600, 255, 740), start=200, end=320, fill=p["accent"], width=7)
    draw.arc((745, 610, 885, 750), start=20, end=140, fill=p["accent"], width=7)


def render_pin_png(title: str, angle: str, variant: int = 0, photo_bytes: bytes = b"") -> bytes:
    """Render a polished 1000x1500 original graphic without retailer photos."""
    palette = PALETTES[int(variant or 0) % len(PALETTES)]
    image = Image.new("RGB", (W, H), palette["paper"])
    _gradient_background(image, palette["paper"], tuple(min(255, c + 5) for c in palette["paper"]))
    draw = ImageDraw.Draw(image)
    p = palette

    # Restrained masthead and a strong, magazine-style headline.
    draw.rectangle((0, 0, W, 14), fill=p["accent"])
    draw.ellipse((70, 57, 116, 103), fill=p["ink"])
    draw.line((82, 80, 92, 90, 105, 68), fill=p["panel"], width=5)
    draw.text((135, 61), "JRC FINDS", font=_font(25, bold=True), fill=p["ink"])
    draw.text((730, 67), "MARKET WATCH  /  01", font=_font(16, bold=True), fill=p["muted"])
    draw.line((70, 125, 930, 125), fill=(218, 213, 203), width=2)

    display = _headline(title)
    eyebrow = re.sub(r"\s+", " ", str(angle or "QUICK REFERENCE")).strip().upper()
    if len(eyebrow) > 34:
        eyebrow = re.sub(r"\s+(?:FOR|WITH|AND|OF|TO|THE|A)$", "", eyebrow[:35].rsplit(" ", 1)[0])
    draw.text((76, 165), eyebrow, font=_font(21, bold=True), fill=p["accent"])

    title_face = None
    title_lines = []
    for size in range(76, 47, -2):
        face = _font(size, bold=True, serif=True)
        lines = _wrap(draw, display, face, 845)
        if len(lines) <= 3 and len(lines) * (size + 10) <= 270:
            title_face, title_lines = face, lines
            break
    if title_face is None:
        title_face = _font(48, bold=True, serif=True)
        title_lines = _wrap(draw, display, title_face, 845)[:3]
    y = 215
    size = getattr(title_face, "size", 58)
    for line in title_lines:
        draw.text((76, y), line, font=title_face, fill=p["ink"])
        y += size + 10
    draw.text((78, max(420, y + 18)), "A practical guide to choosing with confidence",
              font=_font(22), fill=p["muted"])

    # Prefer a matching, reusable photo when one is available. External image
    # providers are best-effort: a temporary outage must not stop original Pin
    # production. The fallback is a topic-specific illustration drawn locally.
    hero_box = (68, 550, 932, 965)
    if photo_bytes:
        try:
            hero = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
            hero = ImageOps.fit(hero, (864, 415), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
            mask = Image.new("L", (864, 415), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, 863, 414), radius=42, fill=255)
            image.paste(hero, (68, 550), mask)
        except (OSError, ValueError):
            photo_bytes = b""
    if not photo_bytes:
        draw.rounded_rectangle(hero_box, radius=42, fill=p["soft"],
                               outline=(224, 219, 209), width=2)
        _illustration(draw, title, p, int(variant or 0))

    # Useful, topic-specific checklist in a clean card with ample spacing.
    draw.rounded_rectangle((68, 1000, 932, 1335), radius=34, fill=p["panel"],
                           outline=(224, 219, 209), width=2)
    draw.text((105, 1035), "3 THINGS WORTH CHECKING", font=_font(21, bold=True), fill=p["accent"])
    checks = list(category_checks(title))[:3]
    row_y = 1090
    for index, label in enumerate(checks, start=1):
        cy = row_y + (index - 1) * 75
        draw.ellipse((105, cy, 151, cy + 46), fill=p["ink"])
        num = str(index)
        box = draw.textbbox((0, 0), num, font=_font(19, bold=True))
        draw.text((128 - (box[2] - box[0]) / 2, cy + 10), num, font=_font(19, bold=True), fill=p["panel"])
        face = _font(25, bold=True)
        lines = _wrap(draw, label.capitalize(), face, 710)
        draw.text((178, cy + 7), lines[0], font=face, fill=p["ink"])
        if index < len(checks):
            draw.line((178, cy + 60, 890, cy + 60), fill=(231, 226, 216), width=2)

    # Quiet footer keeps the graphic branded without crowding the content.
    draw.text((76, 1380), "SAVE THIS GUIDE FOR YOUR NEXT COMPARISON",
              font=_font(17, bold=True), fill=p["ink"])
    draw.text((76, 1420), "Check current specifications and seller policies before buying.",
              font=_font(16), fill=p["muted"])
    draw.rectangle((0, 1480, W, H), fill=p["accent"])

    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()