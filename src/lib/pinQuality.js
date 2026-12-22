const UNUSABLE_TOPIC_CONTEXT = new Set([
  "whatsapp", "cs2", "roblox", "minecraft", "tiktok", "instagram",
  "facebook", "discord", "youtube", "reddit", "twitter", "streaming",
]);

function words(value) {
  return new Set((String(value || "").toLowerCase().match(/[a-z0-9]+/g) || []));
}

function isUsableMarketTerm(value) {
  const raw = String(value || "").replace(/\s+/g, " ").trim().toLowerCase();
  const tokens = words(raw);
  if (!tokens.size || [...tokens].some((word) => UNUSABLE_TOPIC_CONTEXT.has(word))) return false;
  const blocked = [
    /\bnear me\b/, /\bnearby\b/, /\bwhere to buy\b/,
    /\b(?:shop|shops|store|stores)\s+near\b/,
    /\b(?:uk|united kingdom|australia|canada|usa|united states)\b/,
    /\b(?:wirecutter|reviews?|review)\b/,
    /\b(?:black friday|cyber monday|clearance)\b/,
  ];
  return !blocked.some((pattern) => pattern.test(raw));
}

/**
 * Mirrors agent/content_pipeline.py:is_usable_daily_pin_draft.
 * Keep informational drafts held until the same deterministic copy gate passes.
 */
export function isUsableDailyPinDraft(draft = {}) {
  const title = String(draft.title || "").replace(/\s+/g, " ").trim();
  const description = String(draft.description || "").replace(/\s+/g, " ").trim();
  const angle = String(draft.creative_angle || "").trim();
  const keywords = draft.keywords || [];
  if (title.length < 20 || title.length > 100 || description.length < 70 || description.length > 500 || !angle) return false;
  if (!Array.isArray(keywords) || keywords.length === 0) return false;
  const marketTerm = angle.split(" — ").slice(1).join(" — ") || angle;
  if (!isUsableMarketTerm(marketTerm)) return false;
  const marketWords = words(marketTerm);
  for (const word of ["the", "for", "and", "with", "from", "your", "best", "cheap", "under"]) marketWords.delete(word);
  const titleWords = words(title);
  const descriptionWords = words(description);
  if (marketWords.size && (
    ![...marketWords].some((word) => titleWords.has(word))
    || ![...marketWords].some((word) => descriptionWords.has(word))
  )) return false;
  if (title.toLowerCase() && description.toLowerCase().includes(title.toLowerCase())) return false;
  return true;
}
