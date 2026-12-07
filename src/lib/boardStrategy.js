const normalizeBoardName = (value = "") => String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function boardForTopic(topic = "") {
  const value = String(topic || "").toLowerCase();
  if (/\b(?:gift|gifts|present|stocking stuffer)\b/.test(value)) {
    if (/\b(?:women|woman|mom|mother|wife|her)\b/.test(value)) return "Gift Ideas for Women";
    if (/\b(?:men|man|dad|father|husband|him)\b/.test(value)) return "Gift Ideas for Men";
    if (/\b(?:kids|children|child|teen)\b/.test(value)) return "Gift Ideas for Kids";
    return "Gift Ideas";
  }
  if (/\b(?:work glove|work gloves|workwear|construction|tool|tools|drill|saw|safety vest)\b/.test(value)) return "Work Gear & Tools";
  if (/\b(?:dog|cat|pet|puppy|kitten)\b/.test(value)) return "Pet Essentials";
  if (/\b(?:kitchen|cookware|blender|air fryer|coffee maker|lunch bag|lunch bags|food storage)\b/.test(value)) return "Kitchen Finds";
  if (/\b(?:home|storage|organizer|shelf|lamp|bedding|furniture)\b/.test(value)) return "Home & Organization";
  if (/\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\b/.test(value)) return "Beauty & Self-Care";
  if (/\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\b/.test(value)) return "Tech & Everyday Gadgets";
  if (/\b(?:shoe|shoes|boot|boots|sneaker|sneakers|sock|socks|clothing|fashion|apparel)\b/.test(value)) return "Style & Everyday Essentials";
  if (/\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\b/.test(value)) return "Fitness & Outdoor Gear";
  return "Everyday Buying Guides";
}

export { normalizeBoardName };
