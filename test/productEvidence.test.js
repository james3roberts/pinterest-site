import test from "node:test";
import assert from "node:assert/strict";
import { amazonProductAsin, amazonEvidenceMatchesCandidate, safeAffiliateStatus } from "../src/lib/productEvidence.js";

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
