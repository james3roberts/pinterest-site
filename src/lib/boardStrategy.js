const normalizeBoardName = (value = "") => String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function boardForTopic(topic = "") {
  const value = String(topic || "").replace(/\s+/g, " ").toLowerCase();
  if (/\b(?:gift|gifts|present|stocking stuffer)\b/.test(value)) {
    if (/\b(?:women|woman|mom|mother|wife|her)\b/.test(value)) return "Gift Ideas for Women";
    if (/\b(?:men|man|dad|father|husband|him)\b/.test(value)) return "Gift Ideas for Men";
    if (/\b(?:kids|children|child|teen)\b/.test(value)) return "Gift Ideas for Kids";
    return "Gift Ideas";
  }
  if (/\b(?:work glove|work gloves|workwear|construction|jobsite|tool|tools|drill|saw|safety vest)\b/.test(value)) return "Construction Gear That Works";
  if (/\b(?:small space|closet|pantry|storage|organization|organizing|shelf|space saving)\b/.test(value)) return "Small Space Home Organization";
  if (/\b(?:home upgrade|home decor|decor|room makeover|renter friendly|lighting|bedding|furniture)\b/.test(value)) return "Affordable Home Upgrades & Decor";
  if (/\b(?:dog|puppy|pet|cat|kitten)\b/.test(value)) return "Dog Beds & Pet Comfort";
  if (/\b(?:lunch bag|lunch bags|cooler bag|cooler bags|food carrier)\b/.test(value)) return "Insulated Lunch Bags & Coolers";
  if (/\b(?:walking shoe|walking shoes|shoe|shoes|boot|boots|sneaker|sneakers|footwear)\b/.test(value)) return "Walking Shoes & Comfort Footwear";
  if (/\b(?:winter glove|winter gloves|cold weather|thermal glove|heated glove)\b/.test(value)) return "Winter Gloves & Cold-Weather Gear";
  if (/\b(?:kitchen|cookware|blender|air fryer|coffee maker|food storage|meal prep|mixer)\b/.test(value)) return "Kitchen & Meal Prep Essentials";
  if (/\b(?:travel|luggage|jewelry organizer|toiletry|packing cube)\b/.test(value)) return "Travel Organizers & Accessories";
  if (/\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\b/.test(value)) return "Everyday Tech & Accessories";
  if (/\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\b/.test(value)) return "Beauty & Personal Care Finds";
  if (/\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\b/.test(value)) return "Outdoor & Fitness Gear";
  const cleaned = String(topic || "").replace(/^\s*(?:best|top|cheap|affordable)\s+/i, "").trim().replace(/[|: -]+$/g, "");
  const title = cleaned.split(/\s+/).map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
  return title ? `${title} Buying Guides` : "Everyday Buying Guides";
}

export { normalizeBoardName };

export const KNOWN_EXISTING_BOARDS = [
  "Construction Gear That Works",
  "Small Space Home Organization",
  "Affordable Home Upgrades & Decor",
];

const BOARD_DESCRIPTIONS = {
  "Construction Gear That Works": "Practical construction gear, work gloves, jobsite essentials, and tools selected for real work conditions.",
  "Small Space Home Organization": "Space-saving storage, compact organizers, and practical ways to make small rooms, closets, and homes work better.",
  "Affordable Home Upgrades & Decor": "Budget-friendly home improvements, renter-friendly upgrades, and affordable decor ideas that make a home feel more finished.",
  "Gift Ideas for Women": "Useful, thoughtful gift ideas for women across occasions, interests, and practical budgets.",
  "Gift Ideas for Men": "Useful, thoughtful gift ideas for men across occasions, interests, and practical budgets.",
  "Gift Ideas for Kids": "Age-aware gift inspiration for kids, focused on useful, fun, and practical ideas.",
  "Gift Ideas": "Practical gift inspiration, occasion ideas, and useful finds for different people and budgets.",
  "Dog Beds & Pet Comfort": "Dog beds and pet comfort products, with practical comparisons of sizing, support, materials, and care.",
  "Insulated Lunch Bags & Coolers": "Insulated lunch bags, food carriers, and compact coolers for work, school, travel, and everyday use.",
  "Walking Shoes & Comfort Footwear": "Walking shoes and comfort footwear, with practical comparisons of fit, cushioning, traction, and everyday support.",
  "Winter Gloves & Cold-Weather Gear": "Winter gloves and cold-weather accessories for work, commuting, outdoor activities, and everyday use.",
  "Kitchen & Meal Prep Essentials": "Useful kitchen tools, meal-prep gear, and everyday appliances with practical buying comparisons.",
  "Travel Organizers & Accessories": "Travel organizers and compact accessories that help keep luggage, toiletries, and everyday travel items organized.",
  "Everyday Tech & Accessories": "Useful everyday technology and accessories, with compatibility, setup, comfort, and value in mind.",
  "Beauty & Personal Care Finds": "Beauty and personal-care products, with practical comparisons of ingredients, materials, routine fit, and value.",
  "Outdoor & Fitness Gear": "Outdoor and fitness gear for hiking, camping, exercise, and active everyday use.",
  "Everyday Buying Guides": "Practical shopping guides for useful products that do not yet fit one of JRC's established market boards.",
};

export function boardDescriptionForName(name = "") {
  return BOARD_DESCRIPTIONS[name] || `Focused shopping guides and practical comparisons for ${name}. Review fit, features, materials, and current seller details before choosing.`;
}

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
