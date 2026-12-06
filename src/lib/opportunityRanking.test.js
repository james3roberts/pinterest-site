import test from "node:test";
import assert from "node:assert/strict";
import { rankOpportunities, scoreOpportunityPriority } from "./opportunityRanking.js";

const opportunity = (id, values, extra = {}) => ({
  id,
  opportunity_title: id,
  score_explanation: {
    buyer_intent_score: 80,
    product_fit_score: 80,
    evidence_quality_score: 80,
    content_potential_score: 80,
    evidence_freshness_score: 16,
    affiliate_route_status: "unverified",
    ...values,
  },
  ...extra,
});

test("priority compares component strength, not only stored signal score", () => {
  const ranked = rankOpportunities([
    opportunity("high raw score", {}, { score: 95 }),
    opportunity("balanced", {
      buyer_intent_score: 90, product_fit_score: 90,
      evidence_quality_score: 90, content_potential_score: 90,
      evidence_freshness_score: 20,
    }, { score: 70 }),
  ]);
  assert.equal(ranked[0].id, "balanced");
  assert.equal(ranked[0].priority.score, 90);
});

test("missing dimensions count as zero and are disclosed", () => {
  const priority = scoreOpportunityPriority({
    score_explanation: { buyer_intent_score: 100 },
  });
  assert.equal(priority.completeness, 1);
  assert.match(priority.rationale, /1\/5/);
  assert.equal(priority.score, 30);
});

test("component values are bounded and affiliate verification remains a separate gate", () => {
  const priority = scoreOpportunityPriority({
    score_explanation: {
      buyer_intent_score: 150, product_fit_score: -10,
      evidence_quality_score: 50, content_potential_score: 50,
      evidence_freshness_score: 30, affiliate_route_status: "unverified",
    },
  });
  assert.equal(priority.score, 58);
  assert.equal(priority.affiliateVerified, false);
});

test("verified affiliate route is reported but does not distort research priority", () => {
  const unverified = scoreOpportunityPriority(opportunity("a", {}));
  const verified = scoreOpportunityPriority(opportunity("b", {
    affiliate_route_status: "verified",
  }));
  assert.equal(unverified.score, verified.score);
  assert.equal(verified.affiliateVerified, true);
});
