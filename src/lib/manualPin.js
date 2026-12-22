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

function isHttpsUrl(value) {
  if (typeof value !== "string" || !value.trim()) return false;
  try {
    const url = new URL(value.trim());
    return url.protocol === "https:" && Boolean(url.hostname)
      && !url.username && !url.password;
  } catch {
    return false;
  }
}

export function hasVerifiedOriginalArtworkProvenance(altText) {
  return /^JRC Finds original Pin artwork v3: .+$/i.test(String(altText || '').trim());
}

export function hasVerifiedPhotoProvenance(altText) {
  const value = String(altText || "").trim();
  if (!value.startsWith("Photo: ")) return false;
  const [header, remainder] = value.split("; source ", 2);
  if (!remainder) return false;
  const licenseMatch = header.match(/\((?:(?:CC0|PDM);\s*(?=https:\/\/creativecommons\.org\/)|Pixabay;\s*(?=https:\/\/pixabay\.com\/service\/license-summary\/))(https:\/\/[^)]+)\)$/i);
  if (!licenseMatch) return false;
  const [sourceUrl, imageUrl] = remainder.split("; image ", 2);
  if (!imageUrl) return false;
  return [licenseMatch[1], sourceUrl, imageUrl].every((candidate) => {
    try {
      const url = new URL(String(candidate || "").trim());
      return url.protocol === "https:" && Boolean(url.hostname) && !url.username && !url.password;
    } catch {
      return false;
    }
  });
}

export function requiresDestinationConfirmation(pin = {}, destinationUrl = pin.destination_url) {
  return !isInformationalPin(pin) || Boolean(String(destinationUrl || "").trim());
}

export function canManuallyPublishPin(pin = {}) {
  const hasCoreContent = Boolean(
    String(pin.title || "").trim()
    && String(pin.description || "").trim()
    && isHttpsUrl(pin.image_url)
  );
  if (!hasCoreContent || (pin.photo_verified !== true && pin.artwork_verified !== true)) return false;
  const destination = String(pin.destination_url || "").trim();
  if (isInformationalPin(pin)) return !destination || isHttpsUrl(destination);
  return isHttpsUrl(destination);
}

export function canRecordManualPublishPin(pin = {}) {
  return String(pin.status || "").toLowerCase() === "ready" && canManuallyPublishPin(pin);
}

export function buildManualPinFields({ title, description, keywords = [], destinationUrl, boardName, informational = false }) {
  const destination = String(destinationUrl || "").trim();
  // Hashtags should describe the product market, not generic headline words.
  const sourceTerms = (Array.isArray(keywords) && keywords.length
    ? keywords : [String(title || "")]).join(" ");
  const stopWords = new Set(["about", "after", "avoid", "before", "best", "buying", "checklist", "choose", "choosing", "common", "everyday", "find", "for", "guide", "ideas", "into", "mistakes", "more", "over", "product", "products", "shopping", "simple", "that", "their", "these", "this", "title", "tips", "what", "when", "with", "your"]);
  const tags = [...new Set(sourceTerms.toLowerCase()
    .replace(/[^a-z0-9\s-]/g, " ")
    .split(/\s+/)
    .map((word) => word.replace(/^-+|-+$/g, ""))
    .filter((word) => word.length > 2 && !stopWords.has(word)))].slice(0, 5);
  return {
    title: String(title || "").trim(),
    description: String(description || "").trim(),
    hashtags: tags.map((word) => `#${word.replace(/-/g, "")}`).join(" "),
    destination: destination || (informational ? "" : "Not set"),
    boardName: String(boardName || "").trim(),
  };
}

export function buildManualPinPackage(args) {
  const fields = buildManualPinFields(args);
  const lines = [
    `TITLE\n${fields.title}`,
    `DESCRIPTION\n${fields.description}`,
    `HASHTAGS\n${fields.hashtags}`,
    `DESTINATION\n${fields.destination || (args.informational ? "No link (informational Pin)" : "Not set")}`,
    `BOARD\n${fields.boardName}`,
  ];
  return lines.join("\n\n");
}
