// Choose the day's three Pins from the prepared ideas, rising Pinterest markets first.
export function rankPacks(packs, opportunities) {
  return packs.map((pack, order) => {
    const match = new RegExp(pack.match, "i");
    const rise = opportunities.reduce((best, row) => (match.test(row.opportunity_title || "")
      ? Math.max(best, Number(row.score_explanation?.pinterest_category_outbound_click_mom_pct) || 0) : best), 0);
    return { ...pack, rise, order };
  }).sort((a, b) => b.rise - a.rise || a.order - b.order);
}

// Categories used longest ago go first, so the Pins spread wide; rising ones break ties.
export function todaysCards(ranked, usedTitles, postedToday, lastUsed = {}, limit = 3) {
  const cards = [];
  const queue = [...ranked].sort((a, b) => (lastUsed[a.slug] || 0) - (lastUsed[b.slug] || 0));
  for (const pack of queue) {
    if (cards.length >= limit - postedToday) break;
    const used = (sub) => pack.ideas.filter((item) => item.sub === sub && usedTitles.has(item.title)).length;
    const idea = pack.ideas.filter((item) => !usedTitles.has(item.title))
      .sort((a, b) => used(a.sub) - used(b.sub))[0];
    if (idea) cards.push({ pack, idea });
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

export function imagePrompt({ title, points, bottom }) {
  return `Make a vertical 2:3 Pinterest pin in the same bold style as my work gear pins: navy and yellow brush-stroke banners, large realistic photo, green checkmarks.
Headline: "${title}"
Points: ${points.map((point) => `"${point}"`).join(", ")}
Bottom line: "${bottom}"
No brand names or logos. Add no other claims or prices. Spell everything exactly as written.`;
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
