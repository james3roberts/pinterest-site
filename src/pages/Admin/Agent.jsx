import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { rankOpportunities } from "../../lib/opportunityRanking";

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
  const [researchItems, setResearchItems] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [opps, runData, researchData] = await Promise.all([
      supabase.from("agent_opportunities").select("*").order("score", { ascending: false }).limit(40),
      supabase.from("agent_research_runs").select("*").order("created_at", { ascending: false }).limit(8),
      supabase.from("agent_research_items").select("*").order("observed_at", { ascending: false }).limit(30),
    ]);
    if (opps.error) setError(opps.error.message);
    else setOpportunities(opps.data || []);
    if (!runData.error) setRuns(runData.data || []);
    if (!researchData.error) setResearchItems(researchData.data || []);
    else if (!opps.error) setError(researchData.error.message);
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  async function queuePinterestScan() {
    setWorking(true);
    setNotice("");
    setError("");
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "pinterest_trends_scan",
      status: "pending",
      input: { source: "pinterest_official_api", region: "US", trend_type: "growing", limit: 50, include_keywords: true, include_featured_topics: true, featured_interest: "ALL" },
    });
    if (insertError) setError(insertError.message);
    else setNotice("Pinterest discovery queued. The worker will collect shopping categories, outbound-click/save signals, category related searches, growing keywords, and Pinterest's five featured topics with their related searches.");
    setWorking(false);
  }

  async function queueAnalyticsSync() {
    setSyncing(true);
    setNotice("");
    setError("");
    const { data: pending, error: lookupError } = await supabase.from("agent_tasks")
      .select("id")
      .eq("task_type", "pin_analytics_sync")
      .in("status", ["pending", "in_progress"])
      .limit(1);
    if (lookupError) setError("Could not check for an existing analytics sync: " + lookupError.message);
    else if (pending?.length) setNotice("Pinterest click-data sync is already queued.");
    else {
      const { error: insertError } = await supabase.from("agent_tasks").insert({
        task_type: "pin_analytics_sync",
        status: "pending",
        input: { requested_from: "market_hunter_performance_review" },
      });
      if (insertError) setError("Could not queue Pinterest analytics sync: " + insertError.message);
      else setNotice("Pinterest analytics sync queued. The worker will fetch the latest 90-day organic metrics for published Pins.");
    }
    setSyncing(false);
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
            <Link to="/admin" className="text-sm font-semibold text-orange-600">JRC GEAR GUIDE / ADMIN</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">JRC Market Hunter</h1>
            <p className="mt-1 text-sm text-stone-500">Research, opportunity memory, and content planning</p>
          </div>
          <div className="flex flex-wrap gap-2"><Link to="/admin/product-scout" className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white">Product review</Link><Link to="/admin/mobile" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Phone view</Link><Link to="/admin" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50">Dashboard</Link></div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Recent signals shown</p><p className="mt-1 text-3xl font-bold">{researchItems.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Opportunities tracked</p><p className="mt-1 text-3xl font-bold">{opportunities.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Awaiting your review</p><p className="mt-1 text-3xl font-bold">{discovered}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Approved opportunities</p><p className="mt-1 text-3xl font-bold">{approved}</p></div>
        </section>

        <section className="flex flex-col justify-between gap-4 rounded-xl border border-orange-200 bg-white p-5 sm:flex-row sm:items-center">
          <div><h2 className="text-lg font-bold text-stone-900">Market research</h2><p className="mt-1 max-w-2xl text-sm text-stone-600">Run Pinterest-only discovery from your phone. The worker collects shopping categories, category demographics, growing keywords, and Pinterest's featured topics. Qualified related searches can advance to product research.</p>
            {latestRun && <div className="mt-2 text-xs text-stone-400"><p>Last research run: {new Date(latestRun.created_at).toLocaleString()} · {latestRun.status}</p><p className="mt-1">Signals saved: {latestRun.metrics?.raw_signals_saved ?? latestRun.metrics?.signals_collected ?? "—"} · Featured-topic signals: {latestRun.metrics?.featured_topic_signals ?? "—"} · Qualified opportunities: {latestRun.metrics?.qualified_opportunities ?? "—"}</p></div>}
          </div>
          <div className="flex shrink-0 flex-col gap-2">
            <button onClick={queuePinterestScan} disabled={working} className="rounded-lg bg-orange-600 px-5 py-3 text-sm font-bold text-white hover:bg-orange-700 disabled:opacity-50">{working ? "Queueing..." : "Find Pinterest opportunities"}</button>
            <button onClick={queueAnalyticsSync} disabled={syncing} className="rounded-lg border border-stone-300 px-5 py-3 text-sm font-bold text-stone-700 hover:bg-stone-50 disabled:opacity-50">{syncing ? "Queueing..." : "Sync outbound-click results"}</button>
          </div>
        </section>

        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4"><div><h2 className="font-bold text-stone-900">Opportunity radar</h2><p className="text-xs text-stone-500">Pinterest signals help rank research ideas; they are not sales predictions.</p></div><button onClick={load} className="text-sm font-semibold text-orange-600">Refresh</button></div>
          {loading ? <p className="p-6 text-sm text-stone-500">Loading opportunities...</p> : opportunities.length === 0 ? <div className="p-8 text-center"><p className="font-semibold text-stone-800">No research saved yet</p><p className="mt-1 text-sm text-stone-500">No Pinterest research has qualified as an opportunity yet. Run Pinterest discovery and check back after the worker finishes.</p></div> : <div className="divide-y divide-stone-100">{rankedOpportunities.map((item, index) => <article key={item.id} className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-1 text-xs font-semibold ${statusStyles[item.status] || statusStyles.archived}`}>{item.status}</span><span className="text-xs uppercase tracking-wide text-stone-400">{item.opportunity_type}</span><span className="rounded-full bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-700">Recommended #{index + 1}</span></div><h3 className="mt-2 font-bold text-stone-900">{item.opportunity_title}</h3><p className="mt-1 text-sm text-stone-600">{item.niche}</p>
              {item.score_explanation?.qualification_reason && <p className="mt-2 max-w-3xl text-sm text-stone-600">Why it surfaced: {item.score_explanation.qualification_reason}</p>}<p className="mt-2 text-xs text-stone-400">Last observed {new Date(item.last_seen_at).toLocaleString()}</p></div><div className="flex items-center justify-between gap-4 sm:justify-end">{item.status === "discovered" && <div className="flex gap-2"><button onClick={() => setOpportunityStatus(item.id, "approved")} className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-bold text-white">Approve</button><button onClick={() => setOpportunityStatus(item.id, "rejected")} className="rounded-lg border border-stone-300 px-3 py-2 text-xs font-semibold text-stone-600">Dismiss</button></div>}</div></article>)}</div>}
        </section>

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
