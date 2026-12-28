// Choose the day's three Pins from the prepared ideas, rising Pinterest markets first.
export function rankPacks(packs, opportunities) {
  return packs.map((pack, order) => {
    const match = new RegExp(pack.match, "i");
    const rise = opportunities.reduce((best, row) => (match.test(row.opportunity_title || "")
      ? Math.max(best, Number(row.score_explanation?.pinterest_category_outbound_click_mom_pct) || 0) : best), 0);
    return { ...pack, rise, order };
  }).sort((a, b) => b.rise - a.rise || a.order - b.order);
}

// The ten fastest-rising categories with ideas go first; among them, the one used longest ago leads.
export function todaysCards(ranked, usedTitles, postedToday, lastUsed = {}, limit = 3) {
  const cards = [];
  const open = ranked.filter((pack) => pack.ideas.some((item) => !usedTitles.has(item.title)));
  const top = open.filter((pack) => pack.rise > 0).slice(0, 10);
  const rest = open.filter((pack) => !top.includes(pack));
  const oldest = (a, b) => (lastUsed[a.slug] || 0) - (lastUsed[b.slug] || 0);
  for (const pack of [...top.sort(oldest), ...rest.sort(oldest)]) {
    if (cards.length >= limit - postedToday) break;
    const used = (sub) => pack.ideas.filter((item) => item.sub === sub && usedTitles.has(item.title)).length;
    const idea = pack.ideas.filter((item) => !usedTitles.has(item.title))
      .sort((a, b) => used(a.sub) - used(b.sub))[0];
    cards.push({ pack, idea });
  }
  return cards;
}

// Pinterest's fastest-rising categories, and whether any prepared ideas cover each one.
export function topTrends(packs, opportunities, limit = 10) {
  const rises = new Map();
  for (const row of opportunities) {
    const rise = Number(row.score_explanation?.pinterest_category_outbound_click_mom_pct) || 0;
    const name = row.opportunity_title || "";
    if (rise > (rises.get(name) || 0)) rises.set(name, rise);
  }
  return [...rises].sort((a, b) => b[1] - a[1]).slice(0, limit)
    .map(([name, rise]) => ({ name, rise, covered: packs.some((pack) => new RegExp(pack.match, "i").test(name)) }));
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
