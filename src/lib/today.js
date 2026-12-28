// Today's Pins are written from whatever Pinterest is ranking now; there is no fixed topic list.
const BOARDS = [
  [/work|tool|safety|glove/i, "Construction Gear That Works"],
  [/bag|suitcase|luggage|travel/i, "Travel Organizers & Accessories"],
  [/food|kitchen|cook|cutting|cup|mug|drink|bever|oven|bak/i, "Food & Drink Accessories"],
  [/hamper|laundry|organi|storage|closet|shelf/i, "Small-Space Home Organization"],
  [/makeup|skin|nail|hair|sunscreen|beauty|fragrance/i, "Beauty & Personal Care Finds"],
  [/jewel|glasses|wallet|sock|shoe|sneaker|watch|keychain|hat/i, "Fashion & Everyday Accessories"],
  [/home|decor|jar|vanit|incense|pool|spa|water|garden|furniture|lamp|towel/i, "Affordable Home Upgrades & Decor"],
];

// Guides already written on this site.
const GUIDES = [
  [/sunglass/i, "how-to-choose-sunglasses"], [/toiletry|cosmetic.*bag/i, "how-to-choose-a-toiletry-bag"],
  [/food storage/i, "how-to-choose-food-storage-containers"], [/sock/i, "how-to-choose-socks"],
  [/home fragrance/i, "how-to-choose-home-fragrance"], [/hair tool/i, "how-to-choose-hair-tools"],
  [/keychain/i, "how-to-choose-a-keychain"],
];

const ANGLES = [
  ["Check These Before You Buy", "what to check before buying"],
  ["Mistakes to Avoid", "common buying mistakes with"],
  ["Which Type Is Right for You?", "how to compare the types of"],
  ["Care Tips That Make Them Last", "how to look after"],
  ["Small Space or Big Need? Pick the Right Size", "how to choose the size of"],
  ["Gift Buying Made Easier", "how to choose a gift from"],
];

const REUSE_AFTER_DAYS = 45;

export function ideaFor(category, angle) {
  const [headline, about] = angle;
  const name = category.name;
  return {
    title: `${name}: ${headline}`,
    description: `Thinking about ${name.toLowerCase()}? Here is ${about} ${name.toLowerCase()}. Save this for later.`,
    search: name,
    board: BOARDS.find(([match]) => match.test(name))?.[1] || "Shopping Guides",
    tags: `#${name.toLowerCase().replace(/\band\b/g, "").replace(/[^a-z0-9]/g, "")} #shoppingtips`,
    guide: GUIDES.find(([match]) => match.test(name))?.[1] || "",
    about,
  };
}

export function imagePrompt({ title, search, about }) {
  return `Make a vertical 2:3 Pinterest pin in the same bold style as my work gear pins: navy and yellow brush-stroke banners, large realistic photo of ${search.toLowerCase()}, green checkmarks.
Headline: "${title}"
Add four very short, accurate, practical points about ${about} ${search.toLowerCase()}, and a short bottom line.
No brand names, logos, prices, statistics, or health or safety claims. Do not call it a review or a best seller. Check every word is spelled correctly.`;
}

// Categories posted longest ago go first; ties follow Pinterest's ranking.
export function todaysCards(categories, history, postedToday, now = Date.now(), limit = 3) {
  const recent = new Set(history.filter((pin) => now - pin.when < REUSE_AFTER_DAYS * 86400000).map((pin) => pin.title));
  const lastUsed = (name) => Math.max(0, ...history.filter((pin) => pin.category === name).map((pin) => pin.when));
  const queue = categories.map((category, rank) => ({ category, rank, used: lastUsed(category.name) }))
    .sort((a, b) => a.used - b.used || a.rank - b.rank);
  const cards = [];
  for (const { category, rank } of queue) {
    if (cards.length >= limit - postedToday) break;
    const idea = ANGLES.map((angle) => ideaFor(category, angle)).find((item) => !recent.has(item.title));
    if (idea) cards.push({ category, rank: rank + 1, idea });
  }
  return cards;
}

export function readAmazonUrl(value) {
  try {
    const url = new URL(String(value || "").trim());
    return url.protocol === "https:" && /^(www\.)?(amazon\.com|amzn\.to|a\.co)$/.test(url.hostname) ? url.href : null;
  } catch {
    return null;
  }
}

// Accepts a full Pin address or the short pin.it link the phone app copies.
export function readPinUrl(value) {
  try {
    const url = new URL(String(value || "").trim());
    if (url.protocol !== "https:") return null;
    if (url.hostname === "pin.it" && url.pathname.length > 1) return { url: url.href, id: null };
    const id = /^(www\.)?pinterest\.com$/.test(url.hostname) && url.pathname.match(/^\/pin\/(?:[^/]*--)?(\d+)/)?.[1];
    return id ? { url: url.href, id } : null;
  } catch {
    return null;
  }
}
