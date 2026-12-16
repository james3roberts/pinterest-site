import test from "node:test";
import assert from "node:assert/strict";
import { localDateKey } from "./date.js";

test("localDateKey formats local calendar components with zero padding", () => {
  const value = new Date(2026, 11, 6, 23, 45, 0);
  assert.equal(localDateKey(value), "2026-12-06");
});

test("localDateKey uses the supplied date rather than UTC conversion", () => {
  const value = new Date(2026, 0, 2, 0, 15, 0);
  assert.equal(localDateKey(value), "2026-01-02");
});
