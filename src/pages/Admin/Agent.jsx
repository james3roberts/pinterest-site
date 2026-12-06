import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";

const statusStyles = {
  discovered: "bg-sky-100 text-sky-800",
  researching: "bg-amber-100 text-amber-800",
  approved: "bg-emerald-100 text-emerald-800",
  rejected: "bg-stone-200 text-stone-600",
  covered: "bg-violet-100 text-violet-800",
  archived: "bg-stone-100 text-stone-500",
};

function Score({ value }) {
  const score = Number(value || 0);
  return (
    <div className="min-w-16 text-right">
      <div className="text-xl font-bold text-stone-900">{score.toFixed(0)}%</div>
      <div className="text-[10px] uppercase tracking-wide text-stone-400">signal score</div>
    </div>
  );
}

export default function Agent() {
  const [opportunities, setOpportunities] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [opps, runData] = await Promise.all([
      supabase.from("agent_opportunities").select("*").order("score", { ascending: false }).limit(40),
      supabase.from("agent_research_runs").select("*").order("created_at", { ascending: false }).limit(8),
    ]);
    if (opps.error) setError(opps.error.message);
    else setOpportunities(opps.data || []);
    if (!runData.error) setRuns(runData.data || []);
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  async function queueScan() {
    setWorking(true);
    setNotice("");
    setError("");
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "market_scan",
      status: "pending",
      input: { source: "admin_dashboard", requested_at: new Date().toISOString() },
    });
    if (insertError) setError(insertError.message);
    else setNotice("Market scan queued. The Ubuntu worker will pick it up when running.");
    setWorking(false);
  }

  async function setOpportunityStatus(id, status) {
    const { error: updateError } = await supabase.from("agent_opportunities").update({ status }).eq("id", id);
    if (updateError) setError(updateError.message);
    else {
      setNotice(status === "approved" ? "Opportunity approved for content planning." : "Opportunity dismissed.");
      await load();
    }
  }

  const discovered = opportunities.filter((item) => item.status === "discovered").length;
  const approved = opportunities.filter((item) => item.status === "approved").length;
  const latestRun = runs[0];

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5">
          <div>
            <Link to="/admin" className="text-sm font-semibold text-orange-600">JRC GEAR GUIDE / ADMIN</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">JRC Market Hunter</h1>
            <p className="mt-1 text-sm text-stone-500">Research, opportunity memory, and content planning</p>
          </div>
          <div className="flex gap-2"><Link to="/admin/product-scout" className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white">Product Scout</Link><Link to="/admin" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50">Dashboard</Link></div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Opportunities tracked</p><p className="mt-1 text-3xl font-bold">{opportunities.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Awaiting your review</p><p className="mt-1 text-3xl font-bold">{discovered}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-5"><p className="text-sm text-stone-500">Approved opportunities</p><p className="mt-1 text-3xl font-bold">{approved}</p></div>
        </section>

        <section className="flex flex-col justify-between gap-4 rounded-xl border border-orange-200 bg-white p-5 sm:flex-row sm:items-center">
          <div><h2 className="text-lg font-bold text-stone-900">Market research</h2><p className="mt-1 max-w-2xl text-sm text-stone-600">Queue a scan from your phone. The local Ubuntu worker performs the research and writes findings to Supabase. No computer-side login is required once its service is configured.</p>
            {latestRun && <p className="mt-2 text-xs text-stone-400">Last research run: {new Date(latestRun.created_at).toLocaleString()} · {latestRun.status}</p>}
          </div>
          <button onClick={queueScan} disabled={working} className="shrink-0 rounded-lg bg-orange-600 px-5 py-3 text-sm font-bold text-white hover:bg-orange-700 disabled:opacity-50">{working ? "Queueing..." : "Queue market scan"}</button>
        </section>

        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4"><div><h2 className="font-bold text-stone-900">Opportunity radar</h2><p className="text-xs text-stone-500">Scores are heuristic research signals, not probabilities of sales.</p></div><button onClick={load} className="text-sm font-semibold text-orange-600">Refresh</button></div>
          {loading ? <p className="p-6 text-sm text-stone-500">Loading opportunities...</p> : opportunities.length === 0 ? <div className="p-8 text-center"><p className="font-semibold text-stone-800">No research saved yet</p><p className="mt-1 text-sm text-stone-500">Queue a scan, then start the Ubuntu worker to collect its first signals.</p></div> : <div className="divide-y divide-stone-100">{opportunities.map((item) => <article key={item.id} className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-1 text-xs font-semibold ${statusStyles[item.status] || statusStyles.archived}`}>{item.status}</span><span className="text-xs uppercase tracking-wide text-stone-400">{item.opportunity_type}</span></div><h3 className="mt-2 font-bold text-stone-900">{item.opportunity_title}</h3><p className="mt-1 text-sm text-stone-600">{item.niche}</p><p className="mt-2 text-xs text-stone-400">Last observed {new Date(item.last_seen_at).toLocaleString()}</p></div><div className="flex items-center justify-between gap-4 sm:justify-end"><Score value={item.score}/>{item.status === "discovered" && <div className="flex gap-2"><button onClick={() => setOpportunityStatus(item.id, "approved")} className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-bold text-white">Approve</button><button onClick={() => setOpportunityStatus(item.id, "rejected")} className="rounded-lg border border-stone-300 px-3 py-2 text-xs font-semibold text-stone-600">Dismiss</button></div>}</div></article>)}</div>}
        </section>

        <section className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="font-bold text-stone-900">Worker status</h2>
          <p className="mt-1 text-sm text-stone-600">This dashboard queues work; the Ubuntu worker executes it. The worker is not installed or running yet. We'll configure it after the first code milestone.</p>
          <div className="mt-3 flex flex-wrap gap-3 text-xs text-stone-500"><span>Latest run: {latestRun?.status || "None"}</span><span>·</span><span>Tasks are persisted in Supabase</span><span>·</span><span>Publishing remains manual</span></div>
        </section>
      </div>
    </main>
  );
}
