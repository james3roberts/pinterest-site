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
  assert.equal(boardForTopic("something unusual"), "Something Unusual Finds");
});

test("the review UI can select every recommended board and explain board creation", () => {
  assert.ok(BOARD_NAMES.includes("Construction Gear That Works"));
  assert.ok(BOARD_NAMES.includes("Small Space Home Organization"));
  assert.ok(BOARD_NAMES.includes("Affordable Home Upgrades & Decor"));
  assert.ok(BOARD_NAMES.includes("Insulated Lunch Bags & Coolers"));
  assert.ok(BOARD_NAMES.includes("Walking Shoes & Comfort Footwear"));
  assert.equal(KNOWN_EXISTING_BOARDS.length, 3);
  assert.ok(boardDescriptionForName("Insulated Lunch Bags & Coolers").includes("Insulated lunch bags"));
});

test("specific paper, food storage, vehicle, and travel markets avoid broad board collisions", () => {
  assert.equal(boardForTopic("construction paper"), "Office & School Essentials");
  assert.equal(boardForTopic("printer paper for construction plans"), "Office & School Essentials");
  assert.equal(boardForTopic("food storage containers"), "Food & Drink Accessories");
  assert.equal(boardForTopic("car trunk organizer"), "Automotive & Car Accessories");
  assert.equal(boardForTopic("car phone mount"), "Automotive & Car Accessories");
  assert.equal(boardForTopic("vehicle storage accessories"), "Automotive & Car Accessories");
  assert.equal(boardForTopic("packing cubes"), "Travel Organizers & Accessories");
  assert.equal(boardForTopic("travel toiletry bag organizer"), "Travel Organizers & Accessories");
  assert.equal(boardForTopic("bike storage rack"), "Cycling Accessories");
  assert.equal(boardForTopic("bike lights"), "Cycling Accessories");
});

test("gift audience matching uses whole words", () => {
  assert.equal(boardForTopic("gift guide for thermal socks"), "Gift Ideas");
  assert.equal(boardForTopic("gift guide for women thermal socks"), "Gift Ideas for Women");
});

test("board names normalize case and punctuation for matching", () => {
  assert.equal(normalizeBoardName("Gift Ideas for Women!"), normalizeBoardName(" gift ideas FOR women "));
});

test("dynamic board names stay within the registry length limit", () => {
  const name = boardForTopic(" ".concat("extraordinarilylongproductmarket ".repeat(5)));
  assert.ok(name.length <= 50);
  assert.ok(name.endsWith("Finds"));
});

test("garden tools and cold-weather gloves route to distinct market boards", () => {
  assert.equal(boardForTopic("garden tools"), "Garden & Outdoor Living");
  assert.equal(boardForTopic("winter gloves for cycling"), "Winter Gloves & Cold-Weather Gear");
  assert.equal(boardForTopic("baby strollers"), "Baby & Kids Essentials");
  assert.equal(boardForTopic("car dashcam"), "Automotive & Car Accessories");
});

test("pet and outdoor sport submarkets get distinct board names", () => {
  assert.equal(boardForTopic("dog toys"), "Pet Toys & Enrichment");
  assert.equal(boardForTopic("dog leashes"), "Dog Walking & Leashes");
  assert.equal(boardForTopic("cat litter boxes"), "Cat Litter & Hygiene");
  assert.equal(boardForTopic("aquarium accessories"), "Aquarium & Fish Tank Essentials");
  assert.equal(boardForTopic("bird supplies"), "Bird Care & Accessories");
  assert.equal(boardForTopic("camping equipment"), "Camping & Outdoor Essentials");
  assert.equal(boardForTopic("hiking gear"), "Hiking & Trail Gear");
  assert.equal(boardForTopic("fishing tackle"), "Fishing Gear & Tackle");
  assert.equal(boardForTopic("pickleball gear"), "Pickleball Gear & Accessories");
});
