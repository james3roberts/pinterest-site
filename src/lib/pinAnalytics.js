const METRIC_KEYS = {
  outboundClicks: "OUTBOUND_CLICK",
  impressions: "IMPRESSION",
  saves: "SAVE",
  pinClicks: "PIN_CLICK",
};

function metricContainer(payload) {
  if (!payload || typeof payload !== "object") return {};
  if (payload.all && typeof payload.all === "object") return payload.all;
  return Object.values(payload).find((value) =>
    value && typeof value === "object" &&
    (Array.isArray(value.daily_metrics) || value.summary_metrics)
  ) || payload;
}

function readMetrics(payload) {
  const container = metricContainer(payload);
  if (Array.isArray(container.daily_metrics)) {
    return container.daily_metrics.reduce((total, day) => {
      for (const [key, apiKey] of Object.entries(METRIC_KEYS)) {
        total[key] += Number(day?.metrics?.[apiKey]) || 0;
      }
      return total;
    }, { outboundClicks: 0, impressions: 0, saves: 0, pinClicks: 0 });
  }
  const summary = container.summary_metrics || container.metrics || container;
  return Object.fromEntries(
    Object.entries(METRIC_KEYS).map(([key, apiKey]) => [key, Number(summary?.[apiKey]) || 0])
  );
}

/**
 * Sum the latest 90-day Pinterest snapshot for each Pin. Older daily snapshots
 * are intentionally ignored so repeated syncs never inflate lifetime totals.
 */
export function summarizePinterestPinAnalytics(rows = []) {
  const latestByPin = new Map();
  for (const row of rows) {
    const pinId = row?.pin_id;
    if (!pinId) continue;
    const timestamp = Date.parse(row.fetched_at || row.period_end || "") || 0;
    const current = latestByPin.get(pinId);
    if (!current || timestamp > current.timestamp) {
      latestByPin.set(pinId, { row, timestamp });
    }
  }

  const totals = { pinCount: latestByPin.size, outboundClicks: 0, impressions: 0, saves: 0, pinClicks: 0 };
  for (const { row } of latestByPin.values()) {
    const metrics = readMetrics(row.metrics);
    for (const key of Object.keys(METRIC_KEYS)) totals[key] += metrics[key];
  }
  return totals;
}
