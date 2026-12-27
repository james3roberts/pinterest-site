"""Hand-written buying guides for the markets JRC is focusing on."""
import re


def _doc(sections: list[tuple[str, list[str]]]) -> dict:
    def text(value):
        return {"type": "paragraph", "content": [{"type": "text", "text": value}]}

    nodes = []
    for heading, blocks in sections:
        if heading:
            nodes.append({"type": "heading", "attrs": {"level": 2},
                          "content": [{"type": "text", "text": heading}]})
        bullets = [b[2:] for b in blocks if b.startswith("- ")]
        nodes.extend(text(b) for b in blocks if not b.startswith("- "))
        if bullets:
            nodes.append({"type": "bulletList", "content": [
                {"type": "listItem", "content": [text(b)]} for b in bullets]})
    return {"type": "doc", "content": nodes}


GUIDES = [
    {
        "slug": "how-to-choose-sunglasses",
        "match": r"\bsunglasses\b",
        "title": "How to Choose Sunglasses That Protect Your Eyes and Fit Well",
        "excerpt": "What the label should say, why darker lenses are not safer, and how to read frame sizes before ordering online.",
        "content": _doc([
            ("", ["Sunglasses are easy to buy on looks alone. Check protection first, then fit, then style."]),
            ("Look for the UV label", [
                "Choose a pair labeled 100% UV protection or UV400. Lens darkness and color do not tell you how much ultraviolet light is blocked. If a listing does not state UV protection, keep looking."]),
            ("Decide whether you need polarized lenses", [
                "Polarization cuts glare from water, roads and snow. It is a comfort feature and is separate from UV protection.",
                "- Useful for driving, fishing and time on the water.",
                "- Can make some phone, dashboard or instrument screens harder to read."]),
            ("Match the lens and frame to the activity", [
                "- For sport, look for impact-resistant lenses such as polycarbonate and a frame that grips.",
                "- For bright open places, larger or wraparound frames limit light from the sides.",
                "- For everyday carry, a hard case matters, because many lenses scratch easily."]),
            ("Read the frame measurements", [
                "Many frames print three numbers inside the arm, such as 52-18-140: lens width, bridge width and arm length in millimeters. Compare them with a pair that already fits you."]),
            ("Before you order", [
                "- Is UV protection stated in writing?",
                "- Do the measurements match a pair you like?",
                "- Can you return them if they slide or pinch?"]),
        ]),
    },
    {
        "slug": "how-to-choose-food-storage-containers",
        "match": r"\bfood (?:storage|containers?)\b",
        "title": "How to Choose Food Storage Containers You Will Actually Use",
        "excerpt": "Glass, plastic, steel or silicone, which sizes to buy first, and what to check about lids, freezing and reheating.",
        "content": _doc([
            ("", ["The best set is the one that fits your shelves and the meals you really make. Count what you usually store before buying a large set."]),
            ("Pick the material for the job", [
                "- Glass: resists stains and odors and is easy to see into, but heavy and breakable.",
                "- Plastic: light and inexpensive, good for packed lunches, but can stain and scratch over time.",
                "- Stainless steel: tough and light for dry snacks and lunches. Do not microwave it.",
                "- Silicone: folds down to save space, though it can hold on to strong smells."]),
            ("Check the lids", [
                "Lids usually decide whether a set gets used. For soups or anything carried in a bag, look for a sealing gasket and a listing that says leak-resistant or leakproof. Fewer lid sizes means less searching."]),
            ("Freezing and reheating", [
                "- Use only containers labeled for the freezer, microwave, oven or dishwasher for that use. The lid may have different limits from the base.",
                "- Leave room at the top when freezing liquids, because they expand.",
                "- Avoid moving cold glass straight into a hot oven unless the maker says it is safe.",
                "- Loosen or vent the lid before microwaving."]),
            ("Sizes to start with", [
                "A few single portions, a couple of medium boxes for leftovers and one or two large ones cover many kitchens. Add more only when you run out."]),
            ("Before you order", [
                "- Measure your shelf, freezer drawer and lunch bag.",
                "- Check whether empty containers nest.",
                "- See whether replacement lids are sold."]),
        ]),
    },
    {
        "slug": "how-to-choose-a-toiletry-bag",
        "match": r"\b(?:toiletry|cosmetic|makeup) bags?\b",
        "title": "How to Choose a Toiletry or Cosmetic Bag for Travel and Home",
        "excerpt": "Hanging, box or clear pouch: how to pick a size, what makes cleanup easy, and what to know before flying.",
        "content": _doc([
            ("", ["Start with where the bag will sit and the tallest thing that has to fit in it."]),
            ("Choose a style", [
                "- Hanging: useful when counter space is tight, if there is a hook or towel bar.",
                "- Box or train case: stands open and keeps brushes and bottles upright.",
                "- Flat pouch: packs easily and suits a few basics.",
                "- Clear pouch: lets you see contents and can work for airport liquids."]),
            ("Flying with liquids", [
                "For US carry-on bags, the TSA rule generally limits liquids to containers of 3.4 ounces (100 ml) or less, all inside one quart-size clear bag. A large toiletry bag does not meet that just because the bottles are small. Check the TSA website before you travel."]),
            ("Make cleanup easy", [
                "Leaks happen. A wipeable or water-resistant lining and a removable pouch for wet items save trouble. Water-resistant is not the same as waterproof."]),
            ("Check size and hardware", [
                "- Measure your tallest bottle or brush and compare it with the inside height.",
                "- Make sure it fits in your suitcase or gym bag when full.",
                "- Look for sturdy zippers and, on hanging bags, a firm hook."]),
            ("Before you order", [
                "- List what you carry every trip.",
                "- Check the dimensions, not just the photos.",
                "- Read the care instructions."]),
        ]),
    },
    {
        "slug": 'how-to-choose-socks',
        "match": r"\bsocks?\b",
        "title": 'How to Choose Socks for Work and Cold Weather',
        "excerpt": 'Wool or cotton, how tall and how thick, and how to keep a good pair lasting.',
        "content": _doc([('', ['Good socks matter most on long days. Start with your boots or shoes and the weather.']), ('Material', ['Cotton holds on to moisture, which can leave feet cold and clammy. Merino wool helps move moisture, resists odor and keeps some warmth when damp. Many socks blend wool with nylon for wear resistance, so check the percentages.']), ('Height and thickness', ['- Choose a sock that reaches above the top of your boot.', '- Thicker socks add cushion and warmth, but a tight boot can leave feet colder.', '- Try boots on with the socks you plan to wear.']), ('Fit and care', ['The heel pocket should sit on your heel without bunching. Follow the care label, and avoid high heat with wool.'])]),
    },
    {
        "slug": 'how-to-choose-home-fragrance',
        "match": r"\b(?:home fragrances?|candles?|reed diffusers?|wax warmers?)\b",
        "title": 'How to Choose Home Fragrance for Any Room',
        "excerpt": 'Candles, reed diffusers, plug-ins and wax warmers compared, with safety points for homes with children or pets.',
        "content": _doc([('', ['Decide which room you want to scent and how much attention you want to give it.']), ('Compare the types', ['- Candles give light and atmosphere but are an open flame.', '- Reed diffusers run without heat. Their oil can spill and may damage finishes.', '- Plug-ins are low effort and need a suitable outlet.', '- Wax warmers use heat without a flame, and still get hot.']), ('Stay safe', ['Never leave a burning candle unattended, and keep it away from anything that can catch fire. Keep oils and warmers out of reach of children and pets. Some essential oils can harm pets, so ask a veterinarian if you are unsure.']), ('Strength', ['Start light in small rooms and air the space out. If anyone gets a headache or has trouble breathing, stop using it.'])]),
    },
    {
        "slug": 'how-to-choose-hair-tools',
        "match": r"\b(?:hair tools?|hair dryers?|curling irons?|hair straighteners?)\b",
        "title": 'How to Choose Hair Styling Tools',
        "excerpt": 'Heat settings, barrel and plate sizes, safety features and travel checks before buying a hair tool.',
        "content": _doc([('', ['Choose the tool for the styles you actually wear and the hair you have.']), ('Heat control', ['Look for adjustable settings and use the lowest heat that gets the job done. A heat protectant product may help reduce damage.']), ('Size and shape', ['- Smaller curling barrels make tighter curls. Larger ones make looser waves.', '- Narrow straightener plates suit short hair and fringes. Wider plates cover long or thick hair faster.']), ('Safety and travel', ['Keep electrical tools away from water, unplug them after use and replace damaged cords. Automatic shut-off is useful. Before travelling, check voltage, and check airline rules for cordless tools.'])]),
    },
    {
        "slug": 'how-to-choose-a-keychain',
        "match": r"\b(?:keychains?|key rings?)\b",
        "title": 'How to Choose a Keychain That Works for You',
        "excerpt": 'Carabiners, wristlets and key organizers, plus what to check for strength and weight.',
        "content": _doc([('', ['Think about where your keys ride: a pocket, a bag or a belt loop.']), ('Styles', ['- Carabiner clips attach to loops and are quick to remove.', '- Wristlets are easy to find in a bag and hold.', '- Key organizers fold keys together to cut jingling.', '- Tracker holders help find misplaced keys, if you add a compatible tracker.']), ('Strength and weight', ['Check that rings close flat and clips spring shut firmly. A clip sold for keys is not for climbing. Keep the bunch light, since heavy keychains are uncomfortable and may strain some ignition switches.'])]),
    },
    {
        "slug": 'how-to-choose-work-gloves',
        "match": r"\bwork gloves?\b",
        "title": 'How to Choose Work Gloves for the Job',
        "excerpt": 'Knit, coated or leather: match the glove to the hazard, check fit, and know what a glove will not protect against.',
        "content": _doc([('', ['Start with the job and what could hurt your hands. No single glove covers everything.']), ('Common types', ['- Knit gloves are light and inexpensive for handling clean, low-risk items.', '- Coated gloves add grip, including on damp materials, but a basic coating is not cut protection.', '- Leather gloves stand up to rough handling and get stiff if soaked and dried carelessly.']), ('Hazards need rated gloves', ['For cuts, chemicals, heat or electricity, choose gloves rated for that specific hazard and follow your workplace rules. Loose gloves can catch in rotating machinery.']), ('Fit and replacement', ['Fingers should not have much spare length, and you should be able to close your hand easily. Replace gloves that are torn, worn smooth or soaked with something harmful.'])]),
    },
    {
        "slug": 'how-to-choose-coffee-and-tea-cups',
        "match": r"\b(?:coffee|tea) (?:cups?|mugs?)\b",
        "title": 'How to Choose Coffee and Tea Cups',
        "excerpt": 'Material, size, lids and care labels to check before buying mugs, teacups or travel cups.',
        "content": _doc([('', ['Think about how much you drink and where you drink it.']), ('Material', ['- Ceramic and porcelain are familiar at home and can chip.', '- Double-wall glass or steel slows heat loss.', '- Stainless travel cups are tough. Do not microwave them.']), ('Size and shape', ['Check the capacity in ounces and whether the cup fits under your coffee maker and in your car holder. A wide handle is easier to grip.']), ('Care', ['Read the label for dishwasher and microwave use. For travel, look for a lid that is listed as leakproof, and test it with water first.'])]),
    },
    {
        "slug": 'how-to-choose-luggage-accessories',
        "match": r"\b(?:luggage|packing cubes?)\b",
        "title": 'How to Choose Bag and Luggage Accessories',
        "excerpt": 'Packing cubes, tags, straps and scales: what each one solves and what to check before buying.',
        "content": _doc([('', ['Buy for a problem you actually have when you travel.']), ('What helps with what', ['- Packing cubes keep clothes grouped.', '- A luggage scale helps you check weight before the airport.', '- A sturdy tag and a bright strap make a bag easier to spot.']), ('Before you buy', ['Measure your suitcase before choosing cube sizes. Check zippers and stitching. If you want locks on checked bags in the US, look for TSA-accepted locks.']), ('Keep it light', ['Every accessory adds some weight and space, so start small.'])]),
    },
]


def guide_for(topic: str) -> dict | None:
    value = str(topic or "").casefold()
    return next((g for g in GUIDES if re.search(g["match"], value)), None)
