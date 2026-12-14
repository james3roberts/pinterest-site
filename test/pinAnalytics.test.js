import test from "node:test";
import assert from "node:assert/strict";
import { summarizePinterestPinAnalytics } from "../src/lib/pinAnalytics.js";

test("sums outbound clicks, impressions, saves, and pin clicks across Pins", () => {
  const result = summarizePinterestPinAnalytics([
    {
      pin_id: "pin-1",
      fetched_at: "2026-12-14T12:00:00Z",
      metrics: { all: { daily_metrics: [
        { metrics: { OUTBOUND_CLICK: 3, IMPRESSION: 100, SAVE: 5, PIN_CLICK: 8 } },
        { metrics: { OUTBOUND_CLICK: 2, IMPRESSION: 50, SAVE: 1, PIN_CLICK: 4 } },
      ] } },
    },
    {
      pin_id: "pin-2",
      fetched_at: "2026-12-14T12:00:00Z",
      metrics: { all: { summary_metrics: { OUTBOUND_CLICK: 4, IMPRESSION: 200, SAVE: 7, PIN_CLICK: 9 } } },
    },
  ]);
  assert.deepEqual(result, {
    pinCount: 2, outboundClicks: 9, impressions: 350, saves: 13, pinClicks: 21,
  });
});

test("uses only the latest snapshot per Pin to avoid double-counting repeated syncs", () => {
  const result = summarizePinterestPinAnalytics([
    { pin_id: "pin-1", fetched_at: "2026-12-13T12:00:00Z", metrics: { all: { summary_metrics: { OUTBOUND_CLICK: 100 } } } },
    { pin_id: "pin-1", fetched_at: "2026-12-14T12:00:00Z", metrics: { all: { summary_metrics: { OUTBOUND_CLICK: 6 } } } },
  ]);
  assert.equal(result.pinCount, 1);
  assert.equal(result.outboundClicks, 6);
});

test("handles empty or partial analytics responses safely", () => {
  assert.deepEqual(summarizePinterestPinAnalytics([]), {
    pinCount: 0, outboundClicks: 0, impressions: 0, saves: 0, pinClicks: 0,
  });
  assert.equal(summarizePinterestPinAnalytics([{ pin_id: "pin-1", metrics: {} }]).outboundClicks, 0);
});
