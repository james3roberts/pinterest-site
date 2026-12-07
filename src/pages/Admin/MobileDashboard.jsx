import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { supabase } from "../../lib/supabaseClient";
import { rankOpportunities } from "../../lib/opportunityRanking";
import { BOARD_NAMES } from "../../lib/boardStrategy";
import { localDateKey } from "../../lib/date";


export default function MobileDashboard() {
  const { user, signOut } = useAuth();
  const [summary, setSummary] = useState({ opportunities: 0, opportunityItems: [], draftPins: 0, readyPins: 0, manualReadyPins: 0, awaitingGraphicPins: 0, queuedPins: 0, publishedPins: 0, manualPublishedPins: 0, publishIssues: 0, pendingTasks: 0, latestRun: null, latestTask: null, feedbackItems: [], planPins: [] });
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [feedbackWindow, setFeedbackWindow] = useState(30);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    const since = new Date(Date.now() - feedbackWindow * 24 * 60 * 60 * 1000).toISOString();
    const [opportunities, opportunityItems, draftPins, readyPins, manualReadyPins, informationalReadyPins, awaitingGraphicPins, queuedPins, publishedPins, manualPublishedPins, publishIssues, tasks, runs, latestTask, feedbackItems, planPins] = await Promise.all([
      supabase.from("agent_opportunities").select("id", { count: "exact", head: true }).eq("status", "discovered"),
      supabase.from("agent_opportunities").select("id,opportunity_title,niche,score,score_explanation,last_seen_at").eq("status", "discovered").order("score", { ascending: false }).limit(40),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "draft"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "ready"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["draft", "ready"]).eq("pin_type", "commercial").not("image_url", "is", null).not("destination_url", "is", null).not("title", "is", null).not("description", "is", null),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["draft", "ready"]).eq("pin_type", "informational").not("image_url", "is", null).not("title", "is", null).not("description", "is", null),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "draft").is("image_url", null),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["queued", "publishing"]),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "published"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).eq("status", "manual_published"),
      supabase.from("pinterest_pins").select("id", { count: "exact", head: true }).in("status", ["publish_failed", "publish_unknown"]),
      supabase.from("agent_tasks").select("id", { count: "exact", head: true }).eq("status", "pending"),
      supabase.from("agent_research_runs").select("status,created_at,metrics").order("created_at", { ascending: false }).limit(1),
      supabase.from("agent_tasks").select("task_type,status,created_at,completed_at,error_message,result").order("created_at", { ascending: false }).limit(1),
      supabase.from("agent_decision_feedback").select("id,opportunity_title_snapshot,niche_snapshot,reason_category,reason_notes,created_at,reviewed_at").gte("created_at", since).order("created_at", { ascending: false }).limit(30),
      supabase.from("pinterest_pins").select("id,pin_type,planned_publish_date,daily_slot,daily_slot_position,status,board_name").not("planned_publish_date", "is", null).gte("planned_publish_date", localDateKey()).order("planned_publish_date", { ascending: true }).order("daily_slot_position", { ascending: true }).limit(250),
    ]);
    const failed = [opportunities, opportunityItems, draftPins, readyPins, manualReadyPins, informationalReadyPins, awaitingGraphicPins, queuedPins, publishedPins, manualPublishedPins, publishIssues, tasks, runs, latestTask, feedbackItems, planPins].find((result) => result.error);
    if (failed) setError(failed.error.message);
    setSummary({
      opportunities: opportunities.count ?? 0,
      opportunityItems: rankOpportunities(opportunityItems.data ?? []).slice(0, 3),
      draftPins: draftPins.count ?? 0,
      readyPins: readyPins.count ?? 0,
      manualReadyPins: (manualReadyPins.count ?? 0) + (informationalReadyPins.count ?? 0),
      awaitingGraphicPins: awaitingGraphicPins.count ?? 0,
      queuedPins: queuedPins.count ?? 0,
      publishedPins: publishedPins.count ?? 0,
      manualPublishedPins: manualPublishedPins.count ?? 0,
      publishIssues: publishIssues.count ?? 0,
      pendingTasks: tasks.count ?? 0,
      latestRun: runs.data?.[0] ?? null,
      latestTask: latestTask.data?.[0] ?? null,
      feedbackItems: feedbackItems.data ?? [],
      planPins: planPins.data ?? [],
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
      if (!selected) {
        setError("This idea is no longer in the current list. Refresh and try again.");
        setWorking(false);
        return;
      }
      const { data: savedFeedback, error: feedbackError } = await supabase.from("agent_decision_feedback").insert({
        opportunity_id: selected.id,
        decision: "rejected",
        reason_category: "Skipped — no reason given",
        opportunity_title_snapshot: selected.opportunity_title,
        niche_snapshot: selected.niche,
      }).select("id").single();
      if (feedbackError) {
        setError("Could not save this decision: " + feedbackError.message);
        setWorking(false);
        return;
      }
      const { data: updated, error: updateError } = await supabase.from("agent_opportunities")
        .update({ status: "rejected" }).eq("id", id).eq("status", "discovered").select("id").maybeSingle();
      if (updateError || !updated) {
        if (savedFeedback?.id) await supabase.from("agent_decision_feedback").delete().eq("id", savedFeedback.id);
        setError(updateError?.message || "This idea was already changed. Refresh to see its current status.");
      } else {
        setMessage("Skipped. Your choice is saved in decision history.");
        await refresh();
      }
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
        ? "Approved. Product research, Pin drafts, and graphics have been queued for preparation. Nothing is published and no affiliate links are added automatically."
        : "Opportunity dismissed.");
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
    { to: "/admin/pins", title: "Review Pins", description: "Copy the ready-to-upload Pin package, save its image, and record manual uploads.", symbol: "01" },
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
          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.opportunities}</p><p className="mt-1 text-xs leading-tight text-stone-300">Ideas to decide</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.manualReadyPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Ready to post</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.awaitingGraphicPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Awaiting graphics</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.manualPublishedPins + summary.publishedPins}</p><p className="mt-1 text-xs leading-tight text-stone-300">Uploaded Pins</p></div>
            <div className="rounded-xl bg-white/10 p-3"><p className="text-2xl font-bold">{loading ? "—" : summary.publishIssues}</p><p className="mt-1 text-xs leading-tight text-stone-300">Needs attention</p></div>
          </div>
          <Link to="/admin/pins" className="mt-3 flex min-h-11 items-center justify-center rounded-xl bg-orange-500 px-4 text-sm font-bold text-white">Review Pins and approve publishing</Link>
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <div className="flex items-start justify-between gap-3">
            <div><h2 className="font-bold text-stone-900">Publishing plan</h2><p className="mt-1 text-sm text-stone-600">Daily target: 5 commercial + 2 informational Pins. Every Pin still needs your approval.</p></div>
            <Link to="/admin/pins" className="shrink-0 text-sm font-semibold text-orange-700">Review</Link>
          </div>
          {(() => {
            const today = localDateKey();
            const todayPins = summary.planPins.filter((pin) => pin.planned_publish_date === today);
            const commercial = todayPins.filter((pin) => (pin.daily_slot || pin.pin_type) === "commercial").length;
            const informational = todayPins.filter((pin) => (pin.daily_slot || pin.pin_type) === "informational").length;
            const nextDays = new Set(summary.planPins.map((pin) => pin.planned_publish_date)).size;
            return <div className="mt-3">
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-xl bg-stone-50 p-3"><p className="text-xl font-bold text-stone-900">{loading ? "—" : commercial}/5</p><p className="text-xs text-stone-600">Commercial today</p></div>
                <div className="rounded-xl bg-stone-50 p-3"><p className="text-xl font-bold text-stone-900">{loading ? "—" : informational}/2</p><p className="text-xs text-stone-600">Informational today</p></div>
                <div className="rounded-xl bg-stone-50 p-3"><p className="text-xl font-bold text-stone-900">{loading ? "—" : summary.planPins.length}</p><p className="text-xs text-stone-600">Planned Pins</p></div>
                <div className="rounded-xl bg-stone-50 p-3"><p className="text-xl font-bold text-stone-900">{loading ? "—" : summary.queuedPins}</p><p className="text-xs text-stone-600">Approved queue</p></div>
              </div>
              {todayPins.length === 0 && !loading && <p className="mt-3 text-sm text-stone-500">Today's plan is empty or the worker has not filled it yet. Drafts are not automatically approved.</p>}
              {todayPins.length > 0 && <div className="mt-3 space-y-2">{todayPins.slice(0, 7).map((pin) => <div key={pin.id} className="flex items-center justify-between gap-3 rounded-lg border border-stone-100 px-3 py-2 text-sm"><span className="font-medium text-stone-800">{pin.daily_slot === "informational" ? "Informational" : "Commercial"} · #{pin.daily_slot_position || "—"}</span><span className="text-right text-xs text-stone-500">{pin.board_name || "Board not assigned"} · {pin.status.replaceAll("_", " ")}</span></div>)}</div>}
              <p className="mt-3 text-xs text-stone-500">Plan covers {nextDays} scheduled date(s) in the current rolling window. Approval remains individual.</p>
            </div>;
          })()}
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><h2 className="font-bold text-stone-900">Pinterest board setup</h2><p className="mt-1 text-sm text-stone-600">These are the exact board names the agent assigns to new Pins.</p></div>
            <button type="button" onClick={async () => { try { await navigator.clipboard.writeText(BOARD_NAMES.join("\n")); setNotice("All 13 board names copied. Create them in Pinterest using these exact names."); } catch { setNotice("Clipboard unavailable. Open the board list below and copy the names manually."); } }} className="min-h-10 rounded-lg border border-stone-300 px-3 text-sm font-semibold">Copy all names</button>
          </div>
          <details className="mt-3">
            <summary className="cursor-pointer text-sm font-semibold text-orange-700">Show all {BOARD_NAMES.length} boards</summary>
            <ol className="mt-2 grid grid-cols-1 gap-2 text-sm text-stone-700 sm:grid-cols-2">
              {BOARD_NAMES.map((name) => <li key={name} className="rounded-lg bg-stone-50 px-3 py-2">{name}</li>)}
            </ol>
          </details>
          <p className="mt-2 text-xs text-stone-500">Until Pinterest API access allows board creation, create these boards manually once. The agent will keep using the same names and can create missing boards automatically when permitted.</p>
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4">
          <div className="flex items-start justify-between gap-3">
            <div><h2 className="font-bold text-stone-900">Needs your decision</h2><p className="mt-1 text-sm text-stone-600">A simple yes starts research and prepares drafts. Nothing publishes until you approve an individual Pin.</p></div>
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
                  <button onClick={() => decideOpportunity(item.id, "approved")} disabled={working} className="min-h-11 rounded-lg bg-emerald-700 px-3 py-2 text-sm font-bold text-white disabled:opacity-50">Yes — research it</button>
                  <button onClick={() => decideOpportunity(item.id, "rejected")} disabled={working} className="min-h-11 rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold text-stone-700 disabled:opacity-50">No — skip it</button>
                </div>
              </article>
            ))}
          </div>}
        </section>

<details className="rounded-2xl border border-stone-200 bg-white p-4"><summary className="cursor-pointer list-none font-bold text-stone-900">Decision history</summary><div className="mt-3">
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
        </div></details>

<details className="rounded-2xl border border-stone-200 bg-white p-4"><summary className="cursor-pointer list-none font-bold text-stone-900">Worker status and manual scan</summary><div className="mt-3">
          <div className="flex items-start justify-between gap-3">
            <div><h2 className="font-bold text-stone-900">Run market research</h2><p className="mt-1 text-sm text-stone-600">Send a scan request to the Ubuntu worker.</p></div>
            <span className="rounded-full bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-700">Quick action</span>
          </div>
          <button onClick={queueScan} disabled={working} className="mt-4 min-h-12 w-full rounded-xl bg-orange-600 px-4 py-3 text-base font-bold text-white disabled:opacity-50">{working ? "Queueing scan…" : "Queue a market scan"}</button>
          {summary.latestRun && <p className="mt-3 text-xs text-stone-500">Last research run: {summary.latestRun.status} · {new Date(summary.latestRun.created_at).toLocaleString()}</p>}
          {summary.latestTask && <div className="mt-3 rounded-lg bg-stone-50 p-3 text-xs text-stone-600"><p className="font-semibold text-stone-800">Latest worker task: {summary.latestTask.task_type.replaceAll("_", " ")} · {summary.latestTask.status}</p><p className="mt-1">Queued {new Date(summary.latestTask.created_at).toLocaleString()}{summary.latestTask.completed_at ? " · Finished " + new Date(summary.latestTask.completed_at).toLocaleString() : ""}</p>{summary.latestTask.error_message && <p className="mt-1 text-red-700">Task error: {summary.latestTask.error_message}</p>}</div>}
          <p className="mt-2 text-xs text-stone-500">This shows the latest recorded task, not a live process heartbeat. If the worker is idle, its current online status cannot be confirmed from this screen.</p>
        </div></details>

        {message && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{message}</div>}
        {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

<details className="rounded-2xl border border-stone-200 bg-white p-4"><summary className="cursor-pointer list-none font-bold text-stone-900">More dashboard links</summary><div className="mt-3">
          <div className="flex items-center justify-between px-1"><h2 className="font-bold text-stone-900">Quick access</h2><button onClick={refresh} className="min-h-10 px-2 text-sm font-semibold text-orange-700">Refresh</button></div>
          {actions.map((action) => (
            <Link key={action.to} to={action.to} className="flex min-h-20 items-center gap-4 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm active:bg-stone-50">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-orange-50 text-sm font-bold text-orange-700">{action.symbol}</span>
              <span className="min-w-0 flex-1"><span className="block font-bold text-stone-900">{action.title}</span><span className="mt-1 block text-sm leading-snug text-stone-500">{action.description}</span></span>
              <span className="text-xl text-stone-400" aria-hidden="true">›</span>
            </Link>
          ))}
        </div></details>
      </div>
    </main>
  );
}
