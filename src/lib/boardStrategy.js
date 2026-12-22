const normalizeBoardName = (value = "") => String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function boardForTopic(topic = "") {
  const value = String(topic || "").replace(/\s+/g, " ").toLowerCase();
  if (/\b(?:construction paper|printer paper|copy paper|notebook paper|cardstock|printer labels)\b/.test(value)) return "Office & School Essentials";
  if (/\b(?:food storage|food containers?|meal prep containers?|lunch containers?)\b/.test(value)) return "Food & Drink Accessories";
  if (/\b(?:gift|gifts|present|stocking stuffer)\b/.test(value)) {
    if (/\b(?:women|woman|mom|mother|wife|her)\b/.test(value)) return "Gift Ideas for Women";
    if (/\b(?:men|man|dad|father|husband|him)\b/.test(value)) return "Gift Ideas for Men";
    if (/\b(?:kids|children|child|teen)\b/.test(value)) return "Gift Ideas for Kids";
    return "Gift Ideas";
  }
  if (/\b(?:car phone mounts?|car chargers?|car seat covers?|trunk organizers?|car trunk organizers?|car organizers?|vehicle storage|dashcams?|dash cams?|floor mats?|car mats?|car bike racks?|motorcycle accessories|auto accessories)\b/.test(value)) return "Automotive & Car Accessories";
  if (/\b(?:packing cubes?|luggage organizers?|travel toiletry bags?|travel organizers?|suitcase organizers?|passport holders?|travel accessories)\b/.test(value)) return "Travel Organizers & Accessories";
  if (/\b(?:cycling accessories|bicycle accessories|bike accessories|cycling gear|bike storage|bicycle storage|bike racks?|bicycle racks?|bike lights?|bicycle lights?|bike helmets?|bicycle helmets?)\b/.test(value)) return "Cycling Accessories";
  if (/\b(?:work glove|work gloves|workwear|construction|jobsite|drill|saw|safety vest|toolbox|hand tools?|power tools?|cordless tools?|impact driver)\b/.test(value)) return "Construction Gear That Works";
  if (/\b(?:small space|closet|pantry|storage|organization|organizing|shelf|space saving)\b/.test(value)) return "Small Space Home Organization";
  if (/\b(?:home upgrade|home decor|decor|room makeover|renter friendly|lighting|bedding|furniture)\b/.test(value)) return "Affordable Home Upgrades & Decor";
  if (/\b(?:dog bed|dog beds|cat bed|cat beds|pet bed|pet beds)\b/.test(value)) return "Dog Beds & Pet Comfort";
  if (/\b(?:pet toy|pet toys|dog toy|dog toys|cat toy|cat toys|enrichment)\b/.test(value)) return "Pet Toys & Enrichment";
  if (/\b(?:dog leash|dog leashes|dog harness|dog harnesses|dog walking)\b/.test(value)) return "Dog Walking & Leashes";
  if (/\b(?:cat litter|litter box|litter boxes|cat hygiene)\b/.test(value)) return "Cat Litter & Hygiene";
  if (/\b(?:aquarium|fish tank|fish tanks)\b/.test(value)) return "Aquarium & Fish Tank Essentials";
  if (/\b(?:bird supplies|bird care|bird cage|bird feeder)\b/.test(value)) return "Bird Care & Accessories";
  if (/\b(?:dog|puppy|pet|cat|kitten)\b/.test(value)) return "Pet Essentials";
  if (/\b(?:baby|babies|stroller|car seat|carseat|diaper|crib|toddler|child|children|kids|toy|toys|high chair)\b/.test(value)) return "Baby & Kids Essentials";
  if (/\b(?:office|school|stationery|notebook|printer|paper|pencil|calculator|desk supplies)\b/.test(value)) return "Office & School Essentials";
  if (/\b(?:automotive|auto|vehicle|car|dashcam|tire|tyre|motorcycle|scooter|ebike|car accessory)\b/.test(value)) return "Automotive & Car Accessories";
  if (/\b(?:book|books|textbook|workbook|flashcards|learning|study aid|educational)\b/.test(value)) return "Books & Learning Finds";
  if (/\b(?:guitar|piano|drum|microphone|amplifier|instrument|ukulele|violin|music gear|recording)\b/.test(value)) return "Music & Instruments";
  if (/\b(?:craft|hobby|sewing|crochet|knitting|beads|resin|scrapbook|embroidery|cricut|art supplies)\b/.test(value)) return "Crafts & Hobby Supplies";
  if (/\b(?:winter glove|winter gloves|cold weather|thermal glove|heated glove)\b/.test(value)) return "Winter Gloves & Cold-Weather Gear";
  if (/\b(?:camping|tent|sleeping bag|camp stove)\b/.test(value)) return "Camping & Outdoor Essentials";
  if (/\b(?:hiking|trail|trekking)\b/.test(value)) return "Hiking & Trail Gear";
  if (/\b(?:fishing|tackle|fishing rod)\b/.test(value)) return "Fishing Gear & Tackle";
  if (/\b(?:cycling|bicycle|bike accessories)\b/.test(value)) return "Cycling Accessories";
  if (/\b(?:pickleball)\b/.test(value)) return "Pickleball Gear & Accessories";
  if (/\b(?:golf)\b/.test(value)) return "Golf Gear & Accessories";
  if (/\b(?:soccer)\b/.test(value)) return "Soccer Gear & Accessories";
  if (/\b(?:sports|basketball|football|baseball|tennis|hunting|kayak|fitness|exercise|workout|gym)\b/.test(value)) return "Sports & Recreation Gear";
  if (/\b(?:garden|gardening|lawn|patio|grill|mower|planter|greenhouse)\b/.test(value)) return "Garden & Outdoor Living";
  if (/\b(?:cleaning|vacuum|mop|detergent|broom|washer|dryer|laundry|steamer|iron|trash bin)\b/.test(value)) return "Home Cleaning & Laundry";
  if (/\b(?:tea|water bottle|tumbler|thermos|drinkware|food storage)\b/.test(value)) return "Food & Drink Accessories";
  if (/\b(?:lunch bag|lunch bags|cooler bag|cooler bags|food carrier)\b/.test(value)) return "Insulated Lunch Bags & Coolers";
  if (/\b(?:walking shoe|walking shoes|shoe|shoes|boot|boots|sneaker|sneakers|footwear)\b/.test(value)) return "Walking Shoes & Comfort Footwear";
  if (/\b(?:kitchen|cookware|blender|air fryer|coffee maker|food storage|meal prep|mixer)\b/.test(value)) return "Kitchen & Meal Prep Essentials";
  if (/\b(?:travel|luggage|jewelry organizer|toiletry|packing cube)\b/.test(value)) return "Travel Organizers & Accessories";
  if (/\b(?:headphone|headphones|earbud|earbuds|phone|laptop|keyboard|monitor|gaming|tech)\b/.test(value)) return "Everyday Tech & Accessories";
  if (/\b(?:skincare|skin care|makeup|serum|shampoo|beauty|hair care)\b/.test(value)) return "Beauty & Personal Care Finds";
  if (/\b(?:fitness|exercise|hiking|camping|outdoor|running|bike|bikes)\b/.test(value)) return "Outdoor & Fitness Gear";
  const cleaned = String(topic || "").replace(/^\s*(?:best|top|cheap|affordable)\s+/i, "").trim().replace(/[|: -]+$/g, "");
  const title = cleaned.split(/\s+/).map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
  const boundedTitle = title.slice(0, 42).trim();
  return boundedTitle ? `${boundedTitle} Finds` : "Everyday Finds";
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
  "Pet Toys & Enrichment": "Pet toys, enrichment products, and activity accessories for dogs and cats.",
  "Dog Walking & Leashes": "Dog leashes, harnesses, walking accessories, and practical outdoor gear for everyday pet walks.",
  "Cat Litter & Hygiene": "Cat litter, litter boxes, liners, and practical products for everyday cat care.",
  "Aquarium & Fish Tank Essentials": "Aquarium equipment, fish tank supplies, filtration, and accessories for aquatic pets.",
  "Bird Care & Accessories": "Bird cages, feeders, toys, and practical supplies for pet bird care.",
  "Pet Essentials": "Useful pet products and everyday care accessories across dogs, cats, and other household pets.",
  "Camping & Outdoor Essentials": "Camping equipment and practical outdoor products for trips, campsites, and overnight use.",
  "Hiking & Trail Gear": "Hiking and trail accessories, with practical comparisons of fit, durability, and outdoor use.",
  "Fishing Gear & Tackle": "Fishing equipment, tackle, and accessories for different fishing styles and conditions.",
  "Cycling Accessories": "Cycling gear and bicycle accessories for commuting, road riding, and recreation.",
  "Pickleball Gear & Accessories": "Pickleball paddles, balls, bags, and accessories for practice and play.",
  "Golf Gear & Accessories": "Golf equipment and accessories for practice, play, and course use.",
  "Soccer Gear & Accessories": "Soccer balls, training gear, and accessories for players and teams.",
  "Insulated Lunch Bags & Coolers": "Insulated lunch bags, food carriers, and compact coolers for work, school, travel, and everyday use.",
  "Walking Shoes & Comfort Footwear": "Walking shoes and comfort footwear, with practical comparisons of fit, cushioning, traction, and everyday support.",
  "Winter Gloves & Cold-Weather Gear": "Winter gloves and cold-weather accessories for work, commuting, outdoor activities, and everyday use.",
  "Kitchen & Meal Prep Essentials": "Useful kitchen tools, meal-prep gear, and everyday appliances with practical buying comparisons.",
  "Travel Organizers & Accessories": "Travel organizers and compact accessories that help keep luggage, toiletries, and everyday travel items organized.",
  "Everyday Tech & Accessories": "Useful everyday technology and accessories, with compatibility, setup, comfort, and value in mind.",
  "Beauty & Personal Care Finds": "Beauty and personal-care products, with practical comparisons of ingredients, materials, routine fit, and value.",
  "Outdoor & Fitness Gear": "Outdoor and fitness gear for hiking, camping, exercise, and active everyday use.",
  "Baby & Kids Essentials": "Baby gear, kids products, toys, and practical family essentials, with age and use-case details checked carefully.",
  "Office & School Essentials": "Office equipment, school supplies, desk accessories, and practical tools for study and work.",
  "Automotive & Car Accessories": "Useful car, vehicle, and mobility accessories with fitment and compatibility checked before choosing.",
  "Books & Learning Finds": "Books, learning tools, study aids, and educational products for different interests and age groups.",
  "Music & Instruments": "Musical instruments, recording accessories, and audio equipment for practice and creative work.",
  "Crafts & Hobby Supplies": "Craft materials, hobby equipment, sewing, art, and creative supplies for hands-on projects.",
  "Sports & Recreation Gear": "Sports equipment and recreation accessories for fitness, team sports, cycling, and outdoor activities.",
  "Garden & Outdoor Living": "Garden tools, patio products, lawn care, and outdoor living essentials.",
  "Home Cleaning & Laundry": "Cleaning tools, laundry equipment, and practical household maintenance products.",
  "Food & Drink Accessories": "Coffee, drinkware, food storage, and practical accessories for everyday meals and beverages.",
  "Everyday Finds": "Practical product discoveries for useful products that do not yet fit one of JRC's established market boards.",
};

export function boardDescriptionForName(name = "") {
  return BOARD_DESCRIPTIONS[name] || `Focused product discoveries and practical comparisons for ${name}. Review fit, features, materials, and current seller details before choosing.`;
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
  "Pet Toys & Enrichment",
  "Dog Walking & Leashes",
  "Cat Litter & Hygiene",
  "Aquarium & Fish Tank Essentials",
  "Bird Care & Accessories",
  "Pet Essentials",
  "Camping & Outdoor Essentials",
  "Hiking & Trail Gear",
  "Fishing Gear & Tackle",
  "Cycling Accessories",
  "Pickleball Gear & Accessories",
  "Golf Gear & Accessories",
  "Soccer Gear & Accessories",
  "Insulated Lunch Bags & Coolers",
  "Walking Shoes & Comfort Footwear",
  "Winter Gloves & Cold-Weather Gear",
  "Kitchen & Meal Prep Essentials",
  "Travel Organizers & Accessories",
  "Everyday Tech & Accessories",
  "Beauty & Personal Care Finds",
  "Outdoor & Fitness Gear",
  "Baby & Kids Essentials",
  "Office & School Essentials",
  "Automotive & Car Accessories",
  "Books & Learning Finds",
  "Music & Instruments",
  "Crafts & Hobby Supplies",
  "Sports & Recreation Gear",
  "Garden & Outdoor Living",
  "Home Cleaning & Laundry",
  "Food & Drink Accessories",
  "Everyday Finds",
];
