const normalizeBoardName = (value = "") => String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function boardForTopic(topic = "") {
  const value = String(topic).toLowerCase();
  if (/(gift|gifts|present|stocking stuffer)/.test(value)) {
    if (/(women|woman|mom|mother|wife|\bher\b)/.test(value)) return "Gift Ideas for Women";
    if (/(men|man|dad|father|husband|\bhim\b)/.test(value)) return "Gift Ideas for Men";
    if (/(kids|children|child|teen)/.test(value)) return "Gift Ideas for Kids";
    return "Gift Ideas";
  }
  if (/(work glove|workwear|construction|tool|drill|saw|safety vest)/.test(value)) return "Work Gear & Tools";
  if (/(dog|cat|pet|puppy|kitten)/.test(value)) return "Pet Essentials";
  if (/(kitchen|cookware|blender|air fryer|coffee maker|lunch bag|food storage)/.test(value)) return "Kitchen Finds";
  if (/(home|storage|organizer|shelf|lamp|bedding|furniture)/.test(value)) return "Home & Organization";
  if (/(skincare|skin care|makeup|serum|shampoo|beauty|hair care)/.test(value)) return "Beauty & Self-Care";
  if (/(headphone|earbud|phone|laptop|keyboard|monitor|gaming|tech)/.test(value)) return "Tech & Everyday Gadgets";
  if (/(shoe|shoes|boot|boots|sneaker|sock|socks|clothing|fashion|apparel)/.test(value)) return "Style & Everyday Essentials";
  if (/(fitness|exercise|hiking|camping|outdoor|running|bike)/.test(value)) return "Fitness & Outdoor Gear";
  return "Everyday Buying Guides";
}

export { normalizeBoardName };
