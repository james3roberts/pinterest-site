import { boardForTopic } from "./boardStrategy.js";

export function amazonProductAsin(value) {
  try {
    const url = new URL(String(value || "").trim());
    const hostAllowed = url.protocol === "https:" &&
      (url.hostname === "amazon.com" || url.hostname === "www.amazon.com");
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


/**
 * Build commercial Pin drafts only from a candidate whose exact Amazon listing
 * has been manually checked and whose URL/ASIN/timestamp agree.
 */
export function buildVerifiedProductPinDrafts(candidate, angles, maxDrafts = 2) {
  const asin = amazonProductAsin(candidate?.amazon_url);
  const verified = candidate?.status === "verified" &&
    Boolean(candidate?.listing_verified_at) &&
    Boolean(asin) &&
    asin === String(candidate?.asin || "").trim().toUpperCase();
  if (!verified || !Array.isArray(angles)) return [];

  const product = String(candidate.product_title || "").trim();
  if (!product) return [];

  const limit = Math.max(0, Math.min(angles.length, Number.isInteger(maxDrafts) ? maxDrafts : 2));
  return angles.slice(0, limit).map((angle) => ({
    title: String(angle.title(product)).slice(0, 100),
    description: String(angle.description(product)).slice(0, 500),
    status: "draft",
    pin_type: "commercial",
    product_candidate_id: candidate.id,
    destination_url: candidate.amazon_url,
    board_name: boardForTopic(product),
    keywords: [product, candidate.brand, "buying guide", "product comparison"].filter(Boolean),
    creative_angle: angle.name,
    agent_generated: true,
  }));
}


// Strip all query parameters (including any affiliate tag) before a normal product URL is saved.
export function canonicalAmazonProductUrl(value) {
  const asin = amazonProductAsin(value);
  return asin ? `https://www.amazon.com/dp/${asin}` : null;
}
