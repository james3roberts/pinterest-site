import test from "node:test";
import assert from "node:assert/strict";
import { boardForTopic, normalizeBoardName } from "./boardStrategy.js";

test("board matching selects the right audience/topic board", () => {
  assert.equal(boardForTopic("best gifts for women 2026"), "Gift Ideas for Women");
  assert.equal(boardForTopic("best gifts for men"), "Gift Ideas for Men");
  assert.equal(boardForTopic("construction work gloves"), "Work Gear & Tools");
  assert.equal(boardForTopic("dog beds"), "Pet Essentials");
  assert.equal(boardForTopic("insulated lunch bags"), "Kitchen Finds");
  assert.equal(boardForTopic("gift guide for thermal socks"), "Gift Ideas");
  assert.equal(boardForTopic("gift guide for women thermal socks"), "Gift Ideas for Women");
});

test("unknown topics use a stable general board", () => {
  assert.equal(boardForTopic("something unusual"), "Everyday Buying Guides");
});

test("board names normalize case and punctuation for matching", () => {
  assert.equal(normalizeBoardName("Gift Ideas for Women!"), normalizeBoardName(" gift ideas FOR women "));
});
