import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { rankPacks, todaysCards, readPinUrl, readAmazonUrl, topTrends } from "./today.js";

const packs = JSON.parse(readFileSync(new URL("../data/pinPacks.json", import.meta.url)));

test("rising markets come first and used ideas are skipped", () => {
  const ranked = rankPacks(packs, [{ opportunity_title: "Socks And Tights", score_explanation: { pinterest_category_outbound_click_mom_pct: 25 } }]);
  assert.equal(ranked[0].market, "Socks");
  const cards = todaysCards(ranked, new Set([ranked[0].ideas[0].title]), 1, { [ranked[1].slug]: 5 });
  assert.equal(cards.length, 2);
  assert.notEqual(cards[0].idea.title, ranked[0].ideas[0].title);
  assert.ok(cards.every((card) => card.pack.slug !== ranked[1].slug));
});

test("phone and full Pin links are accepted", () => {
  assert.equal(readPinUrl("https://www.pinterest.com/pin/123/").id, "123");
  assert.equal(readPinUrl("https://pin.it/abc").id, null);
  assert.equal(readPinUrl("https://example.com/pin/1"), null);
});

test("only Amazon addresses are accepted as product links", () => {
  assert.ok(readAmazonUrl("https://www.amazon.com/dp/B000"));
  assert.ok(readAmazonUrl("https://amzn.to/abc"));
  assert.equal(readAmazonUrl("https://amazon.com.example.com/dp/B000"), null);
});

test("trending categories beat ones that are not rising, even if used more recently", () => {
  const row = { opportunity_title: "Socks And Tights", score_explanation: { pinterest_category_outbound_click_mom_pct: 25 } };
  const cards = todaysCards(rankPacks(packs, [row]), new Set(), 0, { "how-to-choose-socks": 99 });
  assert.equal(cards[0].pack.market, "Socks");
  assert.deepEqual(topTrends(packs, [row]), [{ name: "Socks And Tights", rise: 25, covered: true }]);
});
