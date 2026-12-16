import test from "node:test";
import assert from "node:assert/strict";
import {
  latestPinterestPinAnalytics,
  readPinterestPinMetrics,
  summarizePinterestPinAnalytics,
} from "../src/lib/pinAnalytics.js";

test("reads daily and summary Pinterest metric responses", () => {
  assert.deepEqual(readPinterestPinMetrics({ all: { daily_metrics: [
    { metrics: { OUTBOUND_CLICK: 3, IMPRESSION: 100, SAVE: 5, PIN_CLICK: 8 } },
    { metrics: { OUTBOUND_CLICK: 2, IMPRESSION: 50, SAVE: 1, PIN_CLICK: 4 } },
  ] } }), { outboundClicks: 5, impressions: 150, saves: 6, pinClicks: 12 });
  assert.deepEqual(readPinterestPinMetrics({ all: { summary_metrics: {
    OUTBOUND_CLICK: 4, IMPRESSION: 200, SAVE: 7, PIN_CLICK: 9,
  } } }), { outboundClicks: 4, impressions: 200, saves: 7, pinClicks: 9 });
});

test("uses only the latest snapshot per Pin to avoid double-counting", () => {
  const rows = [
    { pin_id: "pin-1", fetched_at: "2026-12-13T12:00:00Z", metrics: { all: { summary_metrics: { OUTBOUND_CLICK: 100 } } } },
    { pin_id: "pin-1", fetched_at: "2026-12-14T12:00:00Z", metrics: { all: { summary_metrics: { OUTBOUND_CLICK: 6 } } } },
    { pin_id: "pin-2", fetched_at: "2026-12-14T12:00:00Z", metrics: { all: { summary_metrics: { IMPRESSION: 10 } } } },
  ];
  assert.equal(latestPinterestPinAnalytics(rows).length, 2);
  assert.deepEqual(summarizePinterestPinAnalytics(rows), {
    pinCount: 2, outboundClicks: 6, impressions: 10, saves: 0, pinClicks: 0,
  });
});

test("handles empty or partial analytics responses safely", () => {
  assert.deepEqual(summarizePinterestPinAnalytics([]), {
    pinCount: 0, outboundClicks: 0, impressions: 0, saves: 0, pinClicks: 0,
  });
  assert.equal(summarizePinterestPinAnalytics([{ pin_id: "pin-1", metrics: {} }]).outboundClicks, 0);
});
