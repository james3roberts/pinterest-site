import test from "node:test";
import assert from "node:assert/strict";
import { BOARD_NAMES, KNOWN_EXISTING_BOARDS, boardDescriptionForName, boardForTopic, normalizeBoardName } from "./boardStrategy.js";

test("reuses the three owner-confirmed boards when the market fits", () => {
  assert.equal(boardForTopic("construction work gloves"), "Construction Gear That Works");
  assert.equal(boardForTopic("small space closet organizers"), "Small Space Home Organization");
  assert.equal(boardForTopic("affordable home decor ideas"), "Affordable Home Upgrades & Decor");
});

test("new commercial areas receive clear board recommendations", () => {
  assert.equal(boardForTopic("best gifts for women 2026"), "Gift Ideas for Women");
  assert.equal(boardForTopic("dog beds"), "Dog Beds & Pet Comfort");
  assert.equal(boardForTopic("insulated lunch bags"), "Insulated Lunch Bags & Coolers");
  assert.equal(boardForTopic("walking shoes for seniors"), "Walking Shoes & Comfort Footwear");
  assert.equal(boardForTopic("winter gloves for cycling"), "Winter Gloves & Cold-Weather Gear");
  assert.equal(boardForTopic("travel jewelry organizers"), "Travel Organizers & Accessories");
});

test("unknown markets receive a topic-specific board rather than a forced generic category", () => {
  assert.equal(boardForTopic("something unusual"), "Something unusual Buying Guides");
});

test("the review UI can select every recommended board and explain board creation", () => {
  assert.ok(BOARD_NAMES.includes("Construction Gear That Works"));
  assert.ok(BOARD_NAMES.includes("Small Space Home Organization"));
  assert.ok(BOARD_NAMES.includes("Affordable Home Upgrades & Decor"));
  assert.ok(BOARD_NAMES.includes("Insulated Lunch Bags & Coolers"));
  assert.ok(BOARD_NAMES.includes("Walking Shoes & Comfort Footwear"));\n  assert.equal(KNOWN_EXISTING_BOARDS.length, 3);\n  assert.ok(boardDescriptionForName("Insulated Lunch Bags & Coolers").includes("Insulated lunch bags"));
});

test("gift audience matching uses whole words", () => {
  assert.equal(boardForTopic("gift guide for thermal socks"), "Gift Ideas");
  assert.equal(boardForTopic("gift guide for women thermal socks"), "Gift Ideas for Women");
});

test("board names normalize case and punctuation for matching", () => {
  assert.equal(normalizeBoardName("Gift Ideas for Women!"), normalizeBoardName(" gift ideas FOR women "));
});
