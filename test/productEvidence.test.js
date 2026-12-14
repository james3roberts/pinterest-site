import test from "node:test";
import assert from "node:assert/strict";
import { amazonProductAsin, amazonEvidenceMatchesCandidate, safeAffiliateStatus, buildVerifiedProductPinDrafts, canonicalAmazonProductUrl } from "../src/lib/productEvidence.js";

test("extracts ASINs from common Amazon product URL formats", () => {
  assert.equal(amazonProductAsin("https://www.amazon.com/dp/B095YC5M82?tag=anything"), "B095YC5M82");
  assert.equal(amazonProductAsin("https://amazon.com/gp/product/B012345678/"), "B012345678");
  assert.equal(amazonProductAsin("https://www.amazon.com/gp/aw/d/b012345678"), "B012345678");
  assert.equal(amazonProductAsin("https://www.amazon.com/exec/obidos/ASIN/B012345678"), "B012345678");
});

test("rejects non-Amazon, non-HTTPS, search and malformed URLs", () => {
  for (const value of [
    "http://www.amazon.com/dp/B095YC5M82",
    "https://amazon.com.evil.test/dp/B095YC5M82",
    "https://example.com/dp/B095YC5M82",
    "https://www.amazon.com/s?k=lunch+bag",
    "not a URL",
    "",
  ]) assert.equal(amazonProductAsin(value), null, value);
});

test("affiliate eligibility cannot be granted by a manual status value", () => {
  assert.equal(safeAffiliateStatus("eligible"), "unknown");
  assert.equal(safeAffiliateStatus("unknown"), "unknown");
  assert.equal(safeAffiliateStatus("ineligible"), "ineligible");
  assert.equal(safeAffiliateStatus("not_approved"), "not_approved");
  assert.equal(safeAffiliateStatus("unrecognized"), "unknown");
});

test("requires observed Amazon evidence to match the candidate ASIN", () => {
  assert.equal(amazonEvidenceMatchesCandidate("https://amazon.com/dp/B095YC5M82", "B095YC5M82"), true);
  assert.equal(amazonEvidenceMatchesCandidate("https://amazon.com/dp/B012345678", "B095YC5M82"), false);
  assert.equal(amazonEvidenceMatchesCandidate("https://amazon.com/s?k=lunch+bag", "B095YC5M82"), false);
  assert.equal(amazonEvidenceMatchesCandidate("https://amazon.com/dp/B012345678", null), true);
});


test("rejects Amazon lookalike subdomains that the worker will not accept", () => {
  assert.equal(amazonProductAsin("https://seller.amazon.com/dp/B095YC5M82"), null);
});

test("verified product Pin drafts carry the exact listing destination and matched board", () => {
  const candidate = {
    id: "candidate-1",
    status: "verified",
    product_title: "best gifts for women 2026",
    asin: "B095YC5M82",
    amazon_url: "https://www.amazon.com/dp/B095YC5M82",
    listing_verified_at: "2026-12-11T22:00:00Z",
    brand: "Example",
  };
  const angles = [
    { name: "Buying checklist", title: (p) => `What to check before buying ${p}`, description: (p) => `Compare the details of ${p}.` },
    { name: "Value guide", title: (p) => `Compare ${p} options`, description: (p) => `Review ${p} carefully.` },
  ];
  const drafts = buildVerifiedProductPinDrafts(candidate, angles);
  assert.equal(drafts.length, 2);
  assert.equal(drafts[0].destination_url, candidate.amazon_url);
  assert.equal(drafts[0].board_name, "Gift Ideas for Women");
  assert.equal(drafts[0].product_candidate_id, candidate.id);
  assert.equal(drafts[0].pin_type, "commercial");
});

test("verified Pin draft builder refuses missing, mismatched, or stale verification state", () => {
  const candidate = {
    id: "candidate-1",
    status: "verified",
    product_title: "insulated lunch bags",
    asin: "B095YC5M82",
    amazon_url: "https://www.amazon.com/dp/B000000000",
    listing_verified_at: "2026-12-11T22:00:00Z",
  };
  const angles = [{ name: "Checklist", title: (p) => p, description: (p) => p }];
  assert.deepEqual(buildVerifiedProductPinDrafts(candidate, angles), []);
  candidate.amazon_url = "https://www.amazon.com/dp/B095YC5M82";
  candidate.status = "needs_listing_review";
  assert.deepEqual(buildVerifiedProductPinDrafts(candidate, angles), []);
});


test("canonical product destination strips query parameters and affiliate tags", () => {
  assert.equal(
    canonicalAmazonProductUrl("https://www.amazon.com/dp/B095YC5M82?tag=affiliate-20&ref=abc"),
    "https://www.amazon.com/dp/B095YC5M82",
  );
  assert.equal(canonicalAmazonProductUrl("https://www.amazon.com/s?k=gift"), null);
});
