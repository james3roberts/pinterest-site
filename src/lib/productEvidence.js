export function amazonProductAsin(value) {
  try {
    const url = new URL(String(value || "").trim());
    const hostAllowed = url.protocol === "https:" &&
      (url.hostname === "amazon.com" || url.hostname.endsWith(".amazon.com"));
    if (!hostAllowed) return null;
    const match = url.pathname.match(/\/(?:dp|gp\/product|gp\/aw\/d)\/([A-Z0-9]{10})(?:\/|$)/i)
      || url.pathname.match(/\/exec\/obidos\/ASIN\/([A-Z0-9]{10})(?:\/|$)/i);
    return match ? match[1].toUpperCase() : null;
  } catch {
    return null;
  }
}

// Affiliate eligibility must come from an approved program/campaign record,
// not a manually selected dropdown value on a product listing.
export function safeAffiliateStatus(value) {
  return ["ineligible", "not_approved"].includes(value) ? value : "unknown";
}

export function amazonEvidenceMatchesCandidate(url, candidateAsin) {
  const evidenceAsin = amazonProductAsin(url);
  if (!evidenceAsin) return false;
  return !candidateAsin || evidenceAsin === String(candidateAsin).trim().toUpperCase();
}
