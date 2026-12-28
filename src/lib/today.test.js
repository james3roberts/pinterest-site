import test from "node:test";
import assert from "node:assert/strict";
import { todaysCards, readPinUrl, readAmazonUrl } from "./today.js";

const categories = ["Ovens And Cooktops", "Cutting Boards", "Duffel Bags", "Brand New Category"].map((name) => ({ name, rise: 10 }));
const day = 86400000;

test("cards follow the ranking and then rotate", () => {
  const first = todaysCards(categories, [], 0, 100 * day);
  assert.deepEqual(first.map((card) => card.category.name), ["Ovens And Cooktops", "Cutting Boards", "Duffel Bags"]);
  const history = first.map((card) => ({ title: card.idea.title, category: card.category.name, when: 100 * day }));
  const next = todaysCards(categories, history, 0, 101 * day);
  assert.equal(next[0].category.name, "Brand New Category");
  assert.equal(next[0].idea.board, "Shopping Guides");
  assert.notEqual(next[1].idea.title, first[0].idea.title);
});

test("posted Pins count against today's three", () => {
  assert.equal(todaysCards(categories, [], 2).length, 1);
});

test("Pin and Amazon links are checked", () => {
  assert.equal(readPinUrl("https://www.pinterest.com/pin/123/").id, "123");
  assert.equal(readPinUrl("https://pin.it/abc").id, null);
  assert.ok(readAmazonUrl("https://amzn.to/abc"));
  assert.equal(readAmazonUrl("https://amazon.com.example.com/dp/B000"), null);
});
