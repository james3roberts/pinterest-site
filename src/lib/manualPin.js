export function extractPinterestPinId(value) {
  const raw = String(value || "").trim();
  if (!raw) return null;
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" || !["pinterest.com", "www.pinterest.com"].includes(url.hostname.toLowerCase())) return null;
    return url.pathname.match(/^\/pin\/([0-9]+)\/?$/i)?.[1] || null;
  } catch {
    return null;
  }
}

export function isInformationalPin(pin = {}) {
  return String(pin.daily_slot || pin.pin_type || "").toLowerCase() === "informational";
}

export function canManuallyPublishPin(pin = {}) {
  const hasCoreContent = Boolean(
    String(pin.title || "").trim()
    && String(pin.description || "").trim()
    && String(pin.image_url || "").trim()
  );
  if (!hasCoreContent) return false;
  return isInformationalPin(pin) || Boolean(String(pin.destination_url || "").trim());
}

export function buildManualPinPackage({ title, description, keywords = [], destinationUrl, boardName, informational = false }) {
  const destination = String(destinationUrl || "").trim();
  const sourceTerms = [
    String(title || ""),
    ...(Array.isArray(keywords) ? keywords : []),
  ].join(" ");
  const stopWords = new Set(["about", "after", "before", "best", "buying", "checklist", "choose", "choosing", "everyday", "guide", "ideas", "into", "more", "over", "product", "products", "shopping", "simple", "that", "their", "these", "this", "title", "tips", "what", "when", "with", "your"]);
  const tags = [...new Set(sourceTerms.toLowerCase()
    .replace(/[^a-z0-9\s-]/g, " ")
    .split(/\s+/)
    .map((word) => word.replace(/^-+|-+$/g, ""))
    .filter((word) => word.length > 2 && !stopWords.has(word)))].slice(0, 5);
  const hashtags = tags.map((word) => `#${word.replace(/-/g, "")}`).join(" ");
  const lines = [
    `TITLE\n${String(title || "").trim()}`,
    `DESCRIPTION\n${String(description || "").trim()}`,
    `HASHTAGS\n${hashtags}`,
    destination
      ? `DESTINATION\n${destination}`
      : informational
        ? "DESTINATION\nNo link (informational Pin)"
        : "DESTINATION\nNot set",
    `BOARD\n${String(boardName || "").trim()}`,
  ];
  return lines.join("\n\n");
}
