// Choose the day's three Pins from the prepared ideas, rising Pinterest markets first.
export function rankPacks(packs, opportunities) {
  return packs.map((pack, order) => {
    const match = new RegExp(pack.match, "i");
    const rise = opportunities.reduce((best, row) => (match.test(row.opportunity_title || "")
      ? Math.max(best, Number(row.score_explanation?.pinterest_category_outbound_click_mom_pct) || 0) : best), 0);
    return { ...pack, rise, order };
  }).sort((a, b) => b.rise - a.rise || a.order - b.order);
}

export function todaysCards(ranked, usedTitles, postedToday, limit = 3) {
  const cards = [];
  for (const pack of ranked) {
    if (cards.length >= limit - postedToday) break;
    const idea = pack.ideas.find((item) => !usedTitles.has(item.title));
    if (idea) cards.push({ pack, idea });
  }
  return cards;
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
