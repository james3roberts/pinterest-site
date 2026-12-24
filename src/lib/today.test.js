import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { rankPacks, todaysCards, readPinUrl } from "./today.js";

const packs = JSON.parse(readFileSync(new URL("../data/pinPacks.json", import.meta.url)));

test("rising markets come first and used ideas are skipped", () => {
  const ranked = rankPacks(packs, [{ opportunity_title: "Socks And Tights", score_explanation: { pinterest_category_outbound_click_mom_pct: 25 } }]);
  assert.equal(ranked[0].market, "Socks");
  const cards = todaysCards(ranked, new Set([ranked[0].ideas[0].title]), 1);
  assert.equal(cards.length, 2);
  assert.equal(cards[0].idea.title, ranked[0].ideas[1].title);
});

test("phone and full Pin links are accepted", () => {
  assert.equal(readPinUrl("https://www.pinterest.com/pin/123/").id, "123");
  assert.equal(readPinUrl("https://pin.it/abc").id, null);
  assert.equal(readPinUrl("https://example.com/pin/1"), null);
});
