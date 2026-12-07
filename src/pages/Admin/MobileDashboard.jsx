import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { supabase } from "../../lib/supabaseClient";
import { rankOpportunities } from "../../lib/opportunityRanking";

export default function MobileDashboard() {
  const { user, signOut } = useAuth();
  const [summary, setSummary] = useState({ opportunities: 0, opportunityItems: [], draftPins: 0, readyPins: 0, queuedPins: 0, publishedPins: 0, publishIssues: 0, pendingTasks: 0, latestRun: null, latestTask: null, feedbackItems: [] });
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectCategory, setRejectCategory] = useState("Not useful for JRC");
  const [rejectNotes, setRejectNotes] = useState("");
  const [feedbackWindow, setFeedbackWindow] = useState(30);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    const since = new Date(Date.now() - feedbackWindow * 24 * 60 * 60 * 1000).toISOString();
    const [opportunities, opportunityItems, draftPins, readyPins, queuedPins, publishedPins, publishIssues, tasks, runs, latestTask, feedbackItems] = await Promise.all([
      supabase.from("agent_opportunities").select("id", { count: "exact", head: true }).eq("status", "discovered"),
      supabase.from("agent_opportunities").select("id,opportunity_title,niche,score,score_explanation,last_seen_at").eq("status", "discovered").order("score", { ascending: false }).limit(40),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "draft"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "ready"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["queued", "publishing"]),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "published"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["publish_failed", "publish_unknown"]),
      supabase.from("agent_tasks").select("id", { count: "exact", head: true }).eq("status", "pending"),
      supabase.from("agent_research_runs").select("status,created_at,metrics").order("created_at", { ascending: false }).limit(1),
      supabase.from("agent_tasks").select("task_type,status,created_at,completed_at,error_message,result").order("created_at", { ascending: false }).limit(1),
      supabase.from("agent_decision_feedback").select("id,opportunity_title_snapshot,niche_snapshot,reason_category,reason_notes,created_at,reviewed_at").gte("created_at", since).order("created_at", { ascending: false }).limit(30),
    ]);
    const failed = [opportunities, opportunityItems, draftPins, readyPins, queuedPins, publishedPins, publishIssues, tasks, runs, latestTask, feedbackItems].find((result) => result.error);
    if (failed) setError(failed.error.message);
    setSummary({
      opportunities: opportunities.count ?? 0,
      opportunityItems: rankOpportunities(opportunityItems.data ?? []).slice(0, 3),
      draftPins: draftPins.count ?? 0,
      readyPins: readyPins.count ?? 0,
      queuedPins: queuedPins.count ?? 0,
      publishedPins: publishedPins.count ?? 0,
      publishIssues: publishIssues.count ?? 0,
      pendingTasks: tasks.count ?? 0,
      latestRun: runs.data?.[0] ?? null,
      latestTask: latestTask.data?.[0] ?? null,
      feedbackItems: feedbackItems.data ?? [],
    });
    setLoading(false);
  }, [feedbackWindow]);

  useEffect(() => { refresh(); }, [refresh]);

  async function queueScan() {
    setWorking(true);
    setMessage("");
    setError("");
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "market_scan",
      status: "pending",
      input: { source: "mobile_dashboard", requested_at: new Date().toISOString() },
    });
    if (insertError) setError(insertError.message);
    else {
      setMessage("Market scan queued. Your Ubuntu worker will pick it up when it is running.");
      await refresh();
    }
    setWorking(false);
  }

  async function decideOpportunity(id, status) {
    setWorking(true);
    setError("");
    setMessage("");

    if (status === "rejected") {
      const selected = summary.opportunityItems.find((item) => item.id === id);
      setRejectTarget(selected ?? null);
      setRejectCategory("Not useful for JRC");
      setRejectNotes("");
      setWorking(false);
      return;
    }

    if (status === "approved") {
      // Avoid duplicate queued work if the user taps twice or returns to the page.
      const { data: existingTasks, error: taskLookupError } = await supabase
        .from("agent_tasks")
        .select("id")
        .eq("task_type", "product_scout")
        .in("status", ["pending", "in_progress"])
        .filter("input->>opportunity_id", "eq", id)
        .limit(1);

      if (taskLookupError) {
        setError("Could not check the preparation queue: " + taskLookupError.message);
        setWorking(false);
        return;
      }

      if (!existingTasks?.length) {
        const { error: queueError } = await supabase.from("agent_tasks").insert({
          task_type: "product_scout",
          status: "pending",
          input: {
            opportunity_id: id,
            requested_from: "mobile_dashboard_approval",
            approved_at: new Date().toISOString(),
          },
        });
        if (queueError) {
          setError("The opportunity was not approved because the preparation task could not be queued: " + queueError.message);
          setWorking(false);
          return;
        }
      }
    }

    const { data: updatedOpportunity, error: updateError } = await supabase
      .from("agent_opportunities")
      .update({ status })
      .eq("id", id)
      .eq("status", "discovered")
      .select("id")
      .maybeSingle();

    if (updateError) {
      setError(status === "approved"
        ? "The preparation task is queued, but the opportunity status could not be updated: " + updateError.message
        : updateError.message);
    } else if (!updatedOpportunity) {
      setError(status === "approved"
        ? "The preparation task is queued, but this opportunity was already changed elsewhere. Refresh to see its current status."
        : "This opportunity was already changed elsewhere. Refresh to see its current status.");
      await refresh();
    } else {
      setMessage(status === "approved"
        ? "Approved. Product research, a guide draft, Pin drafts, and graphics have been queued for preparation. Nothing is published and no affiliate links are added automatically."
        : "Opportunity dismissed.");
      await refresh();
    }
    setWorking(false);
  }

  async function saveRejectionFeedback() {
    if (!rejectTarget) return;
    setWorking(true);
    setError("");
    setMessage("");
    const { data: savedFeedback, error: feedbackError } = await supabase.from("agent_decision_feedback").insert({
      opportunity_id: rejectTarget.id,
      decision: "rejected",
      reason_category: rejectCategory,
      reason_notes: rejectNotes.trim() || null,
      opportunity_title_snapshot: rejectTarget.opportunity_title,
      niche_snapshot: rejectTarget.niche,
    }).select("id").single();
    if (feedbackError) {
      setError("Could not save the reason. The opportunity has not been dismissed: " + feedbackError.message);
      setWorking(false);
      return;
    }
    const { data: updated, error: updateError } = await supabase
      .from("agent_opportunities")
      .update({ status: "rejected" })
      .eq("id", rejectTarget.id)
      .eq("status", "discovered")
      .select("id")
      .maybeSingle();
    if (updateError || !updated) {
      // Keep the history truthful: remove the feedback row if the rejection itself did not apply.
      if (savedFeedback?.id) {
        await supabase.from("agent_decision_feedback").delete().eq("id", savedFeedback.id);
      }
      setError(updateError?.message || "This opportunity was already changed. No rejection feedback was retained.");
    } else {
      setMessage("Dismissed and saved for your weekly/monthly review. This feedback is recorded for analysis; it does not silently change the agent's scoring rules.");
      setRejectTarget(null);
      await refresh();
    }
    setWorking(false);
  }

  async function markFeedbackReviewed(id) {
    setWorking(true);
    const { error: updateError } = await supabase.from("agent_decision_feedback")
      .update({ reviewed_at: new Date().toISOString() }).eq("id", id);
    if (updateError) setError(updateError.message);
    else await refresh();
    setWorking(false);
  }

  async function handleSignOut() {
    const { error: signOutError } = await signOut();
    if (signOutError) setError(signOutError.message);
  }

  const actions = [
    { to: "/admin/pins", title: "Review Pins", description: "Check graphics and destinations; approval publishes to the matched board.", symbol: "01" },
    { to: "/admin/agent", title: "Market Hunter", description: "Explore opportunities and detailed research.", symbol: "02" },
    { to: "/admin/product-scout", title: "Product Scout", description: "Review product candidates and monetization routes.", symbol: "03" },
    { to: "/admin/articles", title: "Articles & Guides", description: "Edit the shopping guides behind your Pins.", symbol: "04" },
    { to: "/admin", title: "Full Admin Dashboard", description: "Open the complete desktop-style workspace.", symbol: "05" },
  ];

  return (
    <main className="min-h-screen bg-stone-100 pb-8">
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-xl items-center justify-between gap-3 px-4 py-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-orange-600">JRC Gear Guide</p>
            <h1 className="text-xl font-bold text-stone-900">Phone Dashboard</h1>
          </div>
          <button onClick={handleSignOut} className="min-h-11 rounded-lg border border-stone-300 px-3 text-sm font-semibold text-stone-700">Sign out</button>
        </div>
      </header>

      <div className="mx-auto max-w-xl space-y-4 px-4 py-5">
        <section className="rounded-2xl bg-stone-900 p-5 text-white">
          <p className="text-sm text-stone-300">Your JRC workspace</p>
          <p className="mt-1 break-all text-sm font-medium">{user?.email}</p>
          <div className="mt-5 grid grid-cols-2 gap-2">
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.opportunities}</p><p className="mt-1 text-xs leading-tight text-stone-300">New opportunities</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.draftPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Draft Pins</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.readyPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Ready to approve</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.queuedPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Publishing queue</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.publishedPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Published Pins</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.publishIssues}</p><p className="mt-1 text-xs leading-tight text-stone-300">Publishing issues</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.pendingTasks}</p><p className="mt-1 text-xs leading-tight text-stone-300">Queued tasks</p></div>
          </div>
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <div className="flex items-start justify-between gap-3">
            <div><h2 className="font-bold text-stone-900">Needs your decision</h2><p className="mt-1 text-sm text-stone-600">Approve one to start product research and draft preparation. Dismiss anything that is not worth pursuing.</p></div>
            <Link to="/admin/agent" className="shrink-0 text-sm font-semibold text-orange-700">All research</Link>
          </div>
          {loading ? <p className="mt-3 text-sm text-stone-500">Loading recommendations…</p> : summary.opportunityItems.length === 0 ? <p className="mt-3 rounded-xl bg-stone-50 p-3 text-sm text-stone-600">Nothing is waiting for a decision right now. New opportunities will appear here after research.</p> : <div className="mt-3 space-y-3">
            {summary.opportunityItems.map((item) => (
              <article key={item.id} className="rounded-xl border border-stone-200 p-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0"><h3 className="font-semibold text-stone-900">{item.opportunity_title}</h3><p className="mt-1 text-sm text-stone-500">{item.niche}</p></div>
                  <span className="shrink-0 text-sm font-bold text-stone-700">{item.priority.score}<span className="text-xs font-normal text-stone-400"> priority</span></span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-stone-500">{item.priority.rationale} {item.score_explanation?.qualification_reason || ""}</p>
                <p className="mt-2 text-xs text-stone-500">Affiliate route: <strong className={item.priority.affiliateVerified ? "text-emerald-700" : "text-amber-700"}>{item.priority.affiliateVerified ? "Verified" : "Not verified"}</strong></p>
                <p className="mt-1 text-xs text-stone-400">Priority is a research triage score, not a sales or profit prediction.</p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <button onClick={() => decideOpportunity(item.id, "approved")} disabled={working} className="min-h-11 rounded-lg bg-emerald-700 px-3 py-2 text-sm font-bold text-white disabled:opacity-50">Approve & prepare drafts</button>
                  <button onClick={() => decideOpportunity(item.id, "rejected")} disabled={working} className="min-h-11 rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold text-stone-700 disabled:opacity-50">Dismiss</button>
                </div>
              </article>
            ))}
          </div>}
        </section>

        {rejectTarget && <section className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
          <h2 className="font-bold text-stone-900">Why are you saying no?</h2>
          <p className="mt-1 text-sm text-stone-600">{rejectTarget.opportunity_title}</p>
          <label className="mt-3 block text-sm font-semibold text-stone-700">Main reason
            <select value={rejectCategory} onChange={(event) => setRejectCategory(event.target.value)} className="mt-1 min-h-11 w-full rounded-lg border border-stone-300 bg-white px-3">
              <option>Not useful for JRC</option>
              <option>Too competitive / crowded</option>
              <option>Low earning potential</option>
              <option>Hard to verify products or claims</option>
              <option>Seasonal timing is wrong</option>
              <option>Not a good fit for Pinterest</option>
              <option>Graphics or content would be difficult</option>
              <option>Already covered / duplicate</option>
              <option>Other</option>
            </select>
          </label>
          <label className="mt-3 block text-sm font-semibold text-stone-700">Anything else? (optional)
            <textarea value={rejectNotes} onChange={(event) => setRejectNotes(event.target.value)} rows={3} maxLength={1000} placeholder="Tell the agent what it missed…" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-3 text-sm font-normal"/>
          </label>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <button onClick={saveRejectionFeedback} disabled={working} className="min-h-11 rounded-lg bg-stone-900 px-3 py-2 text-sm font-bold text-white disabled:opacity-50">{working ? "Saving…" : "Save reason & dismiss"}</button>
            <button onClick={() => setRejectTarget(null)} disabled={working} className="min-h-11 rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm font-semibold">Cancel</button>
          </div>
        </section>}

        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <div className="flex items-center justify-between gap-2">
            <div><h2 className="font-bold text-stone-900">Learning from your decisions</h2><p className="mt-1 text-sm text-stone-600">Reasons you've given for dismissing ideas in the selected period.</p></div>
            <div className="flex items-center gap-1"><button onClick={() => setFeedbackWindow(7)} className={feedbackWindow === 7 ? "rounded-lg bg-stone-900 px-2 py-1 text-xs font-semibold text-white" : "rounded-lg bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600"}>7 days</button><button onClick={() => setFeedbackWindow(30)} className={feedbackWindow === 30 ? "rounded-lg bg-stone-900 px-2 py-1 text-xs font-semibold text-white" : "rounded-lg bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600"}>30 days</button><span className="rounded-full bg-stone-100 px-2 py-1 text-xs font-bold text-stone-700">{summary.feedbackItems.length}</span></div>
          </div>
          {summary.feedbackItems.length === 0 ? <p className="mt-3 text-sm text-stone-500">No dismissed ideas recorded yet. Your reasons will build a review history here.</p> : <div className="mt-3 space-y-2">
            {summary.feedbackItems.map((item) => <article key={item.id} className="rounded-xl border border-stone-200 p-3">
              <div className="flex items-start justify-between gap-2"><div className="min-w-0"><p className="font-semibold text-stone-900">{item.opportunity_title_snapshot}</p><p className="text-xs text-stone-500">{item.niche_snapshot || "No niche"} · {new Date(item.created_at).toLocaleDateString()}</p></div><span className="shrink-0 rounded-full bg-stone-100 px-2 py-1 text-xs text-stone-600">{item.reviewed_at ? "Reviewed" : "To review"}</span></div>
              <p className="mt-2 text-sm font-medium text-stone-700">{item.reason_category}</p>
              {item.reason_notes && <p className="mt-1 whitespace-pre-wrap text-sm text-stone-600">{item.reason_notes}</p>}
              {!item.reviewed_at && <button onClick={() => markFeedbackReviewed(item.id)} disabled={working} className="mt-2 min-h-9 rounded-lg border border-stone-300 px-3 text-xs font-semibold text-stone-700">Mark reviewed</button>}
            </article>)}
          </div>}
        </section>

        <section className="rounded-2xl border border-orange-200 bg-white p-4">
          <div className="flex items-start justify-between gap-3">
            <div><h2 className="font-bold text-stone-900">Run market research</h2><p className="mt-1 text-sm text-stone-600">Send a scan request to the Ubuntu worker.</p></div>
            <span className="rounded-full bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-700">Quick action</span>
          </div>
          <button onClick={queueScan} disabled={working} className="mt-4 min-h-12 w-full rounded-xl bg-orange-600 px-4 py-3 text-base font-bold text-white disabled:opacity-50">{working ? "Queueing scan…" : "Queue a market scan"}</button>
          {summary.latestRun && <p className="mt-3 text-xs text-stone-500">Last research run: {summary.latestRun.status} · {new Date(summary.latestRun.created_at).toLocaleString()}</p>}
          {summary.latestTask && <div className="mt-3 rounded-lg bg-stone-50 p-3 text-xs text-stone-600"><p className="font-semibold text-stone-800">Latest worker task: {summary.latestTask.task_type.replaceAll("_", " ")} · {summary.latestTask.status}</p><p className="mt-1">Queued {new Date(summary.latestTask.created_at).toLocaleString()}{summary.latestTask.completed_at ? " · Finished " + new Date(summary.latestTask.completed_at).toLocaleString() : ""}</p>{summary.latestTask.error_message && <p className="mt-1 text-red-700">Task error: {summary.latestTask.error_message}</p>}</div>}
          <p className="mt-2 text-xs text-stone-500">This shows the latest recorded task, not a live process heartbeat. If the worker is idle, its current online status cannot be confirmed from this screen.</p>
        </section>

        {message && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{message}</div>}
        {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <section className="space-y-2">
          <div className="flex items-center justify-between px-1"><h2 className="font-bold text-stone-900">Quick access</h2><button onClick={refresh} className="min-h-10 px-2 text-sm font-semibold text-orange-700">Refresh</button></div>
          {actions.map((action) => (
            <Link key={action.to} to={action.to} className="flex min-h-20 items-center gap-4 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm active:bg-stone-50">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-orange-50 text-sm font-bold text-orange-700">{action.symbol}</span>
              <span className="min-w-0 flex-1"><span className="block font-bold text-stone-900">{action.title}</span><span className="mt-1 block text-sm leading-snug text-stone-500">{action.description}</span></span>
              <span className="text-xl text-stone-400" aria-hidden="true">›</span>
            </Link>
          ))}
        </section>
      </div>
    </main>
  );
}
