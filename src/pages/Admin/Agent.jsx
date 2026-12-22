import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { rankOpportunities } from "../../lib/opportunityRanking";

function marketStage(item) {
  const explanation = item?.score_explanation || {};
  const points = Number(explanation.trend_series_points || 0);
  const direction = explanation.trend_direction || "insufficient history";
  const acceleration = explanation.trend_acceleration || "insufficient history";
  const ageDays = item?.last_seen_at
    ? Math.max(0, (Date.now() - new Date(item.last_seen_at).getTime()) / 86400000)
    : null;
  if (ageDays !== null && ageDays > 60) return "stale";
  if (direction === "declining" && points >= 3) return "fading";
  if (direction === "rising" && acceleration === "accelerating") return "accelerating";
  if (direction === "rising") return "rising";
  if (ageDays !== null && ageDays > 30) return "cooling";
  if (direction === "stable") return "steady";
  return "new watch";
}

const marketStageStyles = {
  accelerating: "bg-emerald-100 text-emerald-800",
  rising: "bg-green-100 text-green-800",
  steady: "bg-stone-100 text-stone-700",
  cooling: "bg-amber-100 text-amber-800",
  fading: "bg-rose-100 text-rose-800",
  stale: "bg-stone-200 text-stone-500",
  "new watch": "bg-sky-100 text-sky-800",
};

const OPPORTUNITY_PAGE_SIZE = 200;

const statusStyles = {
  discovered: "bg-sky-100 text-sky-800",
  researching: "bg-amber-100 text-amber-800",
  approved: "bg-emerald-100 text-emerald-800",
  rejected: "bg-stone-200 text-stone-600",
  covered: "bg-violet-100 text-violet-800",
  archived: "bg-stone-100 text-stone-500",
};


export default function Agent() {
  const [opportunities, setOpportunities] = useState([]);
  const [hasMoreOpportunities, setHasMoreOpportunities] = useState(false);
  const [loadingMoreOpportunities, setLoadingMoreOpportunities] = useState(false);
  const [researchItems, setResearchItems] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [opps, runData, researchData] = await Promise.all([
      supabase.from("agent_opportunities").select("*")
        .order("score", { ascending: false })
        .order("id", { ascending: true })
        .range(0, OPPORTUNITY_PAGE_SIZE - 1),
      supabase.from("agent_research_runs").select("*").order("created_at", { ascending: false }).limit(8),
      supabase.from("agent_research_items").select("*").order("observed_at", { ascending: false }).limit(30),
    ]);
    if (opps.error) setError(opps.error.message);
    else {
      setOpportunities(opps.data || []);
      setHasMoreOpportunities((opps.data || []).length === OPPORTUNITY_PAGE_SIZE);
    }
    if (!runData.error) setRuns(runData.data || []);
    if (!researchData.error) setResearchItems(researchData.data || []);
    else if (!opps.error) setError(researchData.error.message);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
    let refreshTimer;
    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => load(), 500);
    };
    const channel = supabase.channel("jrc-finds-market-radar")
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_opportunities",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_research_runs",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_research_items",
      }, scheduleRefresh)
      .subscribe();
    return () => {
      window.clearTimeout(refreshTimer);
      supabase.removeChannel(channel);
    };
  }, [load]);

  async function loadMoreOpportunities() {
    if (loadingMoreOpportunities || !hasMoreOpportunities) return;
    setLoadingMoreOpportunities(true);
    const offset = opportunities.length;
    const { data, error: queryError } = await supabase
      .from("agent_opportunities")
      .select("*")
      .order("score", { ascending: false })
      .order("id", { ascending: true })
      .range(offset, offset + OPPORTUNITY_PAGE_SIZE - 1);
    if (queryError) {
      setError("More market opportunities could not be loaded: " + queryError.message);
    } else {
      setOpportunities((current) => {
        const known = new Set(current.map((item) => item.id));
        return [...current, ...(data || []).filter((item) => !known.has(item.id))];
      });
      setHasMoreOpportunities((data || []).length === OPPORTUNITY_PAGE_SIZE);
    }
    setLoadingMoreOpportunities(false);
  }

  async function queueMarketDiscovery() {
    setWorking(true);
    setNotice("");
    setError("");
    const { data: pendingScans, error: checkError } = await supabase.from("agent_tasks")
      .select("id")
      .eq("task_type", "market_scan")
      .in("status", ["pending", "in_progress"])
      .limit(1);
    if (checkError) {
      setError("Could not check the market research queue: " + checkError.message);
      setWorking(false);
      return;
    }
    if (pendingScans?.length) {
      setNotice("A free-source market scan is already queued or running. Its results will appear automatically when it finishes.");
      setWorking(false);
      return;
    }
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "market_scan",
      status: "pending",
      input: { source: "free_market_discovery", region: "US", requested_from: "market_hunter_dashboard" },
    });
    if (insertError) setError("Market discovery could not be queued: " + insertError.message);
    else setNotice("Broad free-source market research queued. Official Pinterest shopping trends are added automatically when Pinterest API access is configured; this scan does not depend on that access.");
    setWorking(false);
  }

  async function setOpportunityStatus(id, status) {
    const { error: updateError } = await supabase.from("agent_opportunities").update({ status }).eq("id", id);
    if (updateError) {
      setError(updateError.message);
      return;
    }
    if (status === "approved") {
      const { error: taskError } = await supabase.from("agent_tasks").insert({
        task_type: "topic_pin_drafts",
        status: "pending",
        input: { opportunity_id: id, requested_from: "pinterest_opportunity_approval" },
      });
      if (taskError) setError("Opportunity approved, but Pin drafting could not be queued: " + taskError.message);
      else setNotice("Opportunity approved. Pinterest-only informational Pin drafts are queued; no Amazon products or affiliate links are involved.");
    } else {
      setNotice("Opportunity dismissed.");
    }
    await load();
  }

  const discovered = opportunities.filter((item) => item.status === "discovered").length;
  const approved = opportunities.filter((item) => item.status === "approved").length;
  const latestRun = runs[0];
  const rankedOpportunities = rankOpportunities(opportunities);

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5">
          <div>
            <Link to="/admin" className="text-sm font-semibold text-orange-600">JRC FINDS / ADMIN</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">JRC Market Hunter</h1>
            <p className="mt-1 text-sm text-stone-500">Research, opportunity memory, and content planning</p>
          </div>
          <div className="flex flex-wrap gap-2"><Link to="/admin/mobile" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Phone view</Link><Link to="/admin" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50">Dashboard</Link></div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Recent signals shown</p><p className="mt-1 text-3xl font-bold">{researchItems.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Opportunities shown</p><p className="mt-1 text-3xl font-bold">{opportunities.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Awaiting review (shown)</p><p className="mt-1 text-3xl font-bold">{discovered}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Approved (shown)</p><p className="mt-1 text-3xl font-bold">{approved}</p></div>
        </section>

        <section className="flex flex-col justify-between gap-4 rounded-xl border border-orange-200 bg-white p-5 sm:flex-row sm:items-center">
          <div><h2 className="text-lg font-bold text-stone-900">Market research</h2><p className="mt-1 max-w-2xl text-sm text-stone-600">Free-source market discovery also runs automatically about once a day, even without Pinterest API access. When Pinterest API access is configured, official shopping and trend signals are added on their own schedule. We keep emerging and established product markets in view; a trend is a research lead, not proof of sales.</p>
            {latestRun && <div className="mt-2 text-xs text-stone-400"><p>Last research run: {new Date(latestRun.created_at).toLocaleString()} · {latestRun.status}</p><p className="mt-1">Signals saved: {latestRun.metrics?.raw_signals_saved ?? latestRun.metrics?.signals_collected ?? "—"} · Featured-topic signals: {latestRun.metrics?.featured_topic_signals ?? "—"} · Qualified opportunities: {latestRun.metrics?.qualified_opportunities ?? "—"}</p></div>}
          </div>
          <div className="flex shrink-0 flex-col gap-2">
            <button onClick={queueMarketDiscovery} disabled={working} className="rounded-lg bg-orange-600 px-5 py-3 text-sm font-bold text-white hover:bg-orange-700 disabled:opacity-50">{working ? "Queueing..." : "Find new markets"}</button>
          </div>
        </section>

        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4"><div><h2 className="font-bold text-stone-900">Opportunity radar</h2><p className="text-xs text-stone-500">Pinterest signals help rank research ideas; they are not sales predictions.</p></div><button onClick={load} className="text-sm font-semibold text-orange-600">Refresh</button></div>
          {loading ? <p className="p-6 text-sm text-stone-500">Loading opportunities...</p> : opportunities.length === 0 ? <div className="p-8 text-center"><p className="font-semibold text-stone-800">No research saved yet</p><p className="mt-1 text-sm text-stone-500">No Pinterest research has qualified as an opportunity yet. Run Pinterest discovery and check back after the worker finishes.</p></div> : <div className="divide-y divide-stone-100">{rankedOpportunities.map((item, index) => <article key={item.id} className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-1 text-xs font-semibold ${statusStyles[item.status] || statusStyles.archived}`}>{item.status}</span><span className="text-xs uppercase tracking-wide text-stone-400">{item.opportunity_type}</span><span className={`rounded-full px-2 py-1 text-xs font-semibold ${marketStageStyles[marketStage(item)] || marketStageStyles["new watch"]}`}>{marketStage(item)}</span><span className="rounded-full bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-700">Recommended #{index + 1}</span></div><h3 className="mt-2 font-bold text-stone-900">{item.opportunity_title}</h3><p className="mt-1 text-sm text-stone-600">{item.niche}</p>
              {item.score_explanation?.trend_direction && <p className="mt-2 text-xs font-semibold text-stone-600">Trend: {item.score_explanation.trend_direction}{item.score_explanation.average_observed_growth_pct != null ? ` · average observed change ${item.score_explanation.average_observed_growth_pct}%` : ""}{item.score_explanation.trend_acceleration && item.score_explanation.trend_acceleration !== "insufficient history" ? ` · momentum: ${item.score_explanation.trend_acceleration}` : ""}{item.score_explanation.trend_series_points ? ` · ${item.score_explanation.trend_series_points} history points` : ""}</p>}
              {item.score_explanation?.qualification_reason && <p className="mt-2 max-w-3xl text-sm text-stone-600">Why it surfaced: {item.score_explanation.qualification_reason}</p>}<p className="mt-2 text-xs text-stone-400">Last observed {new Date(item.last_seen_at).toLocaleString()}</p></div><div className="flex items-center justify-between gap-4 sm:justify-end">{item.status === "discovered" && <div className="flex gap-2"><button onClick={() => setOpportunityStatus(item.id, "approved")} className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-bold text-white">Approve</button><button onClick={() => setOpportunityStatus(item.id, "rejected")} className="rounded-lg border border-stone-300 px-3 py-2 text-xs font-semibold text-stone-600">Dismiss</button></div>}</div></article>)}</div>}
        </section>
        {hasMoreOpportunities && (
          <div className="flex justify-center">
            <button
              type="button"
              onClick={loadMoreOpportunities}
              disabled={loadingMoreOpportunities}
              className="rounded-lg border border-stone-300 bg-white px-5 py-3 text-sm font-semibold text-stone-700 transition hover:bg-stone-50 disabled:cursor-wait disabled:opacity-60"
            >
              {loadingMoreOpportunities ? "Loading more…" : "Load more market opportunities"}
            </button>
          </div>
        )}

        <details className="rounded-xl border border-stone-200 bg-white p-4">
          <summary className="cursor-pointer font-semibold text-stone-700">Research details — background information, no action needed</summary>
          <div className="mt-4">
        <section className="rounded-xl border-0 bg-transparent">
          <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4">
            <div><h2 className="font-bold text-stone-900">Collected Pinterest research</h2><p className="text-xs text-stone-500">The agent uses this information as evidence. You do not need to manage it.</p></div>
            <span className="text-xs text-stone-400">{researchItems.length} recent</span>
          </div>
          {researchItems.length === 0 ? <p className="p-6 text-sm text-stone-500">No raw signals saved yet. Run Pinterest discovery to populate this feed.</p> : <div className="divide-y divide-stone-100">{researchItems.map((item) => {
            const qualified = Boolean(item.metadata?.qualified);
            const categoryMetrics = item.metadata?.metrics || {};
            const audience = item.metadata?.demographics || {};
            const audienceParts = [
              ...Object.entries(audience.gender || {}).map(([key, value]) => "Gender " + key + ": " + value),
              ...Object.entries(audience.age || {}).map(([key, value]) => "Age " + key + ": " + value),
            ];
            return <article key={item.id} className="p-5">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded-full px-2 py-1 text-xs font-semibold ${qualified ? "bg-emerald-100 text-emerald-800" : "bg-stone-100 text-stone-600"}`}>{qualified ? "Potential opportunity" : "Raw signal"}</span>
                <span className="text-xs text-stone-400">{item.metadata?.category || "Unclassified"}</span>
                {item.metadata?.metric_label && <span className="text-xs font-medium text-orange-700">Ranked by {item.metadata.metric_label}</span>}
                {(item.metadata?.age_group || item.metadata?.gender) && <span className="text-xs text-stone-400">{[item.metadata?.age_group, item.metadata?.gender].filter(Boolean).join(" · ")}</span>}
                <span className="text-xs text-stone-400">{item.source_name}</span>
              </div>
              <h3 className="mt-2 font-semibold text-stone-900">{item.headline}</h3>
              {item.summary && <p className="mt-1 text-sm text-stone-600">{item.summary}</p>}
              {Object.keys(categoryMetrics).length > 0 && <div className="mt-3 flex flex-wrap gap-2">{Object.entries(categoryMetrics).map(([metric, values]) => <span key={metric} className="rounded-md bg-orange-50 px-2 py-1 text-xs text-orange-800">{metric.replaceAll("_", " ")} · MoM {values?.pct_change_mom ?? "—"}% · relative volume {values?.percent_relative_volume ?? "—"}</span>)}</div>}
              {audienceParts.length > 0 && <p className="mt-2 text-xs text-stone-500">Pinterest audience breakdown: {audienceParts.join(" · ")}</p>}
              {(item.metadata?.time_series || item.metadata?.predicted_time_series) && <p className="mt-1 text-xs text-stone-500">Trend history points: {Object.keys(item.metadata?.time_series || {}).length} · Forecast points: {Object.keys(item.metadata?.predicted_time_series || {}).length}</p>}
              {item.metadata?.score_explanation?.qualification_reason && <p className="mt-2 text-xs text-stone-500">{item.metadata.score_explanation.qualification_reason}</p>}
              <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-stone-400">
                <span>{new Date(item.observed_at).toLocaleString()}</span>
                {item.source_url && <a href={item.source_url} target="_blank" rel="noreferrer" className="font-semibold text-orange-600 hover:underline">Source</a>}
              </div>
            </article>;
          })}</div>}
        </section>
          </div>
        </details>

        <section className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="font-bold text-stone-900">Worker status</h2>
          <p className="mt-1 text-sm text-stone-600">The worker runs as a separate process on your Ubuntu computer. This dashboard can report its latest completed task, but it cannot directly inspect whether the process is currently running.</p>
          <div className="mt-3 flex flex-wrap gap-3 text-xs text-stone-500"><span>Latest run: {latestRun?.status || "None"}</span><span>·</span><span>Tasks are persisted in Supabase</span><span>·</span><span>Publishing remains manual</span></div>
        </section>
      </div>
    </main>
  );
}
