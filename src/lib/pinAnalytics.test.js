import test from "node:test";
import assert from "node:assert/strict";
import {
  buildManualPinAnalyticsMetrics,
  latestPinterestPinAnalytics,
  readPinterestPinMetrics,
  summarizePinterestPinAnalytics,
} from "./pinAnalytics.js";

test("manual metrics are stored in the same normalized shape as Pinterest API metrics", () => {
  const payload = buildManualPinAnalyticsMetrics({
    impressions: 1200, saves: 45, outboundClicks: 18, pinClicks: 90,
  });
  assert.equal(payload.jrc_source, "manual");
  assert.deepEqual(readPinterestPinMetrics(payload), {
    impressions: 1200, saves: 45, outboundClicks: 18, pinClicks: 90,
  });
  assert.throws(() => buildManualPinAnalyticsMetrics({ impressions: -1 }));
  assert.throws(() => buildManualPinAnalyticsMetrics({ saves: 1.5 }));
});

test("reads Pinterest summary metrics from the all container", () => {
  const metrics = readPinterestPinMetrics({
    all: {
      summary_metrics: {
        IMPRESSION: 1200,
        SAVE: 45,
        OUTBOUND_CLICK: 18,
        PIN_CLICK: 90,
      },
    },
  });
  assert.deepEqual(metrics, {
    impressions: 1200,
    saves: 45,
    outboundClicks: 18,
    pinClicks: 90,
  });
});

test("sums daily metrics when Pinterest returns a daily series", () => {
  const metrics = readPinterestPinMetrics({
    all: {
      daily_metrics: [
        { metrics: { IMPRESSION: 10, SAVE: 2, OUTBOUND_CLICK: 1, PIN_CLICK: 4 } },
        { metrics: { IMPRESSION: 15, SAVE: 3, OUTBOUND_CLICK: 2, PIN_CLICK: 5 } },
      ],
    },
  });
  assert.deepEqual(metrics, {
    impressions: 25,
    saves: 5,
    outboundClicks: 3,
    pinClicks: 9,
  });
});

test("keeps only the newest cumulative snapshot per Pin", () => {
  const rows = [
    { pin_id: "pin-1", fetched_at: "2026-12-18T10:00:00Z", metrics: { all: { summary_metrics: { IMPRESSION: 100, SAVE: 4, OUTBOUND_CLICK: 2, PIN_CLICK: 8 } } } },
    { pin_id: "pin-1", fetched_at: "2026-12-19T10:00:00Z", metrics: { all: { summary_metrics: { IMPRESSION: 150, SAVE: 6, OUTBOUND_CLICK: 3, PIN_CLICK: 12 } } } },
    { pin_id: "pin-2", fetched_at: "2026-12-19T10:00:00Z", metrics: { all: { summary_metrics: { IMPRESSION: 50, SAVE: 1, OUTBOUND_CLICK: 1, PIN_CLICK: 2 } } } },
  ];
  assert.equal(latestPinterestPinAnalytics(rows).length, 2);
  assert.deepEqual(summarizePinterestPinAnalytics(rows), {
    pinCount: 2,
    impressions: 200,
    saves: 7,
    outboundClicks: 4,
    pinClicks: 14,
  });
});
