import test from "node:test";
import assert from "node:assert/strict";
import { isHttpsUrl } from "./pinApproval.js";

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
