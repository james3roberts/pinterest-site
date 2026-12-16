const normalizeBoardName = (value = "") => String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function boardForTopic(topic = "") {
  const value = String(topic || "").replace(/\\s+/g, " ").toLowerCase();
  if (/\\b(?:gift|gifts|present|stocking stuffer)\\b/.test(value)) {
    if (/\\b(?:women|woman|mom|mother|wife|her)\\b/.test(value)) return "Gift Ideas for Women";
    if (/\\b(?:men|man|dad|father|husband|him)\\b/.test(value)) return "Gift Ideas for Men";
    if (/\\b(?:kids|children|child|teen)\\b/.test(value)) return "Gift Ideas for Kids";
    return "Gift Ideas";
  }
  if (/\\b(?:work glove|work gloves|workwear|construction|jobsite|tool|tools|drill|saw|safety vest)\\b/.test(value)) return "Construction Gear That Works";
  if (/\\b(?:small space|closet|pantry|storage|organizer|organization|organizing|shelf|space saving)\\b/.test(value)) return "Small Space Home Organization";
  if (/\\b(?:home upgrade|home decor|decor|room makeover|renter friendly|lighting|bedding|furniture)\\b/.test(value)) return "Affordable Home Upgrades & Decor";
  if (/\\b(?:dog|puppy|pet|cat|kitten)\\b/.test(value)) return "Dog Beds & Pet Comfort";
  if (/\\b(?:lunch bag|lunch bags|cooler bag|cooler bags|food carrier)\\b/.test(value)) return "Insulated Lunch Bags & Coolers";
  if (/\\b(?:walking shoe|walking shoes|shoe|shoes|boot|boots|sneaker|sneakers|footwear)\\b/.test(value)) return "Walking Shoes & Comfort Footwear";
  if (/\\b(?:winter glove|winter gloves|cold weather|thermal glove|heated glove)\\b/.test(value)) return "Winter Gloves & Cold-Weather Gear";
  if (/\\b(?:kitchen|cookware|blender|air fryer|coffee maker|food storage|meal prep|mixer)\\b/.test(value)) return "Kitchen & Meal Prep Essentials";
  if (/\\b(?:travel|luggage|jewelry organizer|toiletry|packing cube)\\b/.test(value)) return "Travel Organizers & Accessories";
  if (/\\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\\b/.test(value)) return "Everyday Tech & Accessories";
  if (/\\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\\b/.test(value)) return "Beauty & Personal Care Finds";
  if (/\\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\\b/.test(value)) return "Outdoor & Fitness Gear";
  const cleaned = String(topic || "").replace(/^\\s*(?:best|top|cheap|affordable)\\s+/i, "").trim().replace(/[|: -]+$/g, "");
  return cleaned ? `${cleaned.charAt(0).toUpperCase()}${cleaned.slice(1)} Buying Guides` : "Everyday Buying Guides";
}

export { normalizeBoardName };

// Includes the three owner-confirmed account boards plus relevant boards that
// Market Hunter may recommend creating for a new commercial market.
export const BOARD_NAMES = [
  "Construction Gear That Works",
  "Small Space Home Organization",
  "Affordable Home Upgrades & Decor",
  "Gift Ideas for Women",
  "Gift Ideas for Men",
  "Gift Ideas for Kids",
  "Gift Ideas",
  "Dog Beds & Pet Comfort",
  "Insulated Lunch Bags & Coolers",
  "Walking Shoes & Comfort Footwear",
  "Winter Gloves & Cold-Weather Gear",
  "Kitchen & Meal Prep Essentials",
  "Travel Organizers & Accessories",
  "Everyday Tech & Accessories",
  "Beauty & Personal Care Finds",
  "Outdoor & Fitness Gear",
  "Everyday Buying Guides",
];
