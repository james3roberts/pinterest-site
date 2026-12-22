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

export function readPinterestPinMetrics(payload) {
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

export function buildManualPinAnalyticsMetrics({
  impressions = 0,
  saves = 0,
  outboundClicks = 0,
  pinClicks = 0,
} = {}) {
  const values = { impressions, saves, outboundClicks, pinClicks };
  for (const [name, value] of Object.entries(values)) {
    if (!Number.isSafeInteger(Number(value)) || Number(value) < 0) {
      throw new Error(`${name} must be a non-negative whole number.`);
    }
  }
  return {
    all: {
      summary_metrics: {
        IMPRESSION: Number(impressions),
        SAVE: Number(saves),
        OUTBOUND_CLICK: Number(outboundClicks),
        PIN_CLICK: Number(pinClicks),
      },
    },
    jrc_source: "manual",
  };
}

export function latestPinterestPinAnalytics(rows = []) {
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
  return [...latestByPin.values()].map(({ row }) => row);
}

/** Sum only the newest 90-day snapshot per Pin to avoid double-counting syncs. */
export function summarizePinterestPinAnalytics(rows = []) {
  const latest = latestPinterestPinAnalytics(rows);
  const totals = { pinCount: latest.length, outboundClicks: 0, impressions: 0, saves: 0, pinClicks: 0 };
  for (const row of latest) {
    const metrics = readPinterestPinMetrics(row.metrics);
    for (const key of Object.keys(METRIC_KEYS)) totals[key] += metrics[key];
  }
  return totals;
}
