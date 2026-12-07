import test from "node:test";
import assert from "node:assert/strict";
import { isHttpsUrl, matchesPublishedGuideDestination, validatePinForApproval } from "./pinApproval.js";

test("accepts absolute HTTPS destinations", () => {
  assert.equal(isHttpsUrl("https://jrc.example/guides/boots"), true);
  assert.equal(isHttpsUrl(" https://www.amazon.com/dp/B012345678 "), true);
});

test("rejects non-HTTPS and malformed destinations", () => {
  for (const value of ["", "javascript:alert(1)", "http://example.com", "//example.com/path", "not a URL"]) {
    assert.equal(isHttpsUrl(value), false, String(value));
  }
});

test("rejects URLs containing embedded credentials", () => {
  assert.equal(isHttpsUrl("https://user:pass@example.com/path"), false);
});

test("approval requires copy within Pinterest field limits and HTTPS media/destination", () => {
  assert.deepEqual(validatePinForApproval({
    title: "A useful buying guide",
    description: "Compare fit, materials, and care before choosing.",
    imageUrl: "https://cdn.example/pin.png",
    destinationUrl: "https://jrc.example/guides/example",
  }), []);
});

test("approval blocks missing fields, overlong copy, and unsafe URLs", () => {
  const errors = validatePinForApproval({
    title: "T".repeat(101),
    description: "D".repeat(501),
    imageUrl: "http://cdn.example/pin.png",
    destinationUrl: "",
  });
  assert.equal(errors.length, 4);
  assert.match(errors[0], /100 characters/);
  assert.match(errors[1], /500 characters/);
  assert.match(errors[2], /HTTPS image/);
  assert.match(errors[3], /HTTPS destination/);
});

test("approval rejects blank title and description", () => {
  const errors = validatePinForApproval({
    title: "  ", description: "", imageUrl: "https://cdn.example/pin.png",
    destinationUrl: "https://jrc.example/guides/example",
  });
  assert.match(errors[0], /title/);
  assert.match(errors[1], /description/);
});

test("published guide destination must match the configured JRC origin and exact guide path", () => {
  const expected = {
    destinationUrl: "https://jrc.example/guides/surveyor-vests",
    publicBase: "https://jrc.example/",
    slug: "surveyor-vests",
  };
  assert.equal(matchesPublishedGuideDestination(expected), true);
  assert.equal(matchesPublishedGuideDestination({ ...expected, destinationUrl: "https://attacker.example/guides/surveyor-vests" }), false);
  assert.equal(matchesPublishedGuideDestination({ ...expected, destinationUrl: "https://jrc.example/guides/other" }), false);
  assert.equal(matchesPublishedGuideDestination({ ...expected, destinationUrl: "https://jrc.example/guides/surveyor-vests?redirect=elsewhere" }), false);
  assert.equal(matchesPublishedGuideDestination({ ...expected, publicBase: "" }), false);
});
