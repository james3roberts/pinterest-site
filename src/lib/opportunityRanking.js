// Comparative research prioritization. This is a triage score, not a sales forecast.
const WEIGHTS = {
  buyerIntent: 0.30,
  productFit: 0.25,
  evidence: 0.20,
  content: 0.15,
  freshness: 0.10,
};

function bounded(value, max = 100) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.max(0, Math.min(max, number)) : 0;
}

export function scoreOpportunityPriority(opportunity = {}) {
  const details = opportunity.score_explanation || {};
  const components = {
    buyerIntent: bounded(details.buyer_intent_score),
    productFit: bounded(details.product_fit_score),
    evidence: bounded(details.evidence_quality_score),
    content: bounded(details.content_potential_score),
    freshness: bounded(details.evidence_freshness_score, 20) * 5,
  };
  const score = Math.round(Object.entries(WEIGHTS).reduce(
    (total, [key, weight]) => total + components[key] * weight, 0,
  ));
  const present = [
    "buyer_intent_score", "product_fit_score", "evidence_quality_score",
    "content_potential_score", "evidence_freshness_score",
  ].filter((key) => details[key] !== undefined && details[key] !== null).length;
  const strongest = Object.entries(components).sort((a, b) => b[1] - a[1])[0];
  const weakest = Object.entries(components).sort((a, b) => a[1] - b[1])[0];
  const labels = {
    buyerIntent: "buyer intent",
    productFit: "product fit",
    evidence: "evidence strength",
    content: "content potential",
    freshness: "evidence freshness",
  };
  return {
    score,
    completeness: present,
    strongest: labels[strongest[0]],
    weakest: labels[weakest[0]],
    affiliateVerified: details.affiliate_route_status === "verified",
    rationale: present < 5
      ? `Preliminary ranking: ${present}/5 scoring dimensions recorded; missing dimensions count as zero.`
      : `Strongest: ${labels[strongest[0]]}; biggest gap: ${labels[weakest[0]]}.`,
  };
}

export function rankOpportunities(opportunities = []) {
  return opportunities.map((opportunity) => ({
    ...opportunity,
    priority: scoreOpportunityPriority(opportunity),
  })).sort((a, b) =>
    b.priority.score - a.priority.score ||
    Number(b.score || 0) - Number(a.score || 0) ||
    String(a.opportunity_title || "").localeCompare(String(b.opportunity_title || ""))
  );
}
