import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";

function slugify(value) {
  return String(value || "").toLowerCase().trim()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function localDayStart() {
  const value = new Date();
  value.setHours(0, 0, 0, 0);
  return value.toISOString();
}

export default function Boards() {
  const [boards, setBoards] = useState([]);
  const [todayCounts, setTodayCounts] = useState({});
  const [publishedTodayCounts, setPublishedTodayCounts] = useState({});
  const [readyCounts, setReadyCounts] = useState({});
  const [artworkCounts, setArtworkCounts] = useState({});
  const [targets, setTargets] = useState({});
  const [descriptions, setDescriptions] = useState({});
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newTarget, setNewTarget] = useState("2");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const boardResult = await supabase.from("agent_board_settings")
      .select("board_name,slug,description,daily_target,is_active")
      .order("board_name", { ascending: true });
    const pinRows = [];
    let pinError = null;
    for (let offset = 0; ; offset += 1000) {
      const page = await supabase.from("pinterest_pins")
        .select("board_name,pin_type,status,image_url,created_at,published_at,manual_published_at")
        .eq("pin_type", "informational")
        .order("created_at", { ascending: true })
        .order("id", { ascending: true })
        .range(offset, offset + 999);
      if (page.error) {
        pinError = page.error;
        break;
      }
      const rows = page.data || [];
      pinRows.push(...rows);
      if (rows.length < 1000) break;
    }
    if (boardResult.error) setError(boardResult.error.message);
    else {
      const rows = boardResult.data || [];
      setBoards(rows);
      setTargets(Object.fromEntries(rows.map((row) => [row.board_name, String(row.daily_target)])));
      setDescriptions(Object.fromEntries(rows.map((row) => [row.board_name, row.description || ""])));
    }
    if (pinError) setError((current) => current || pinError.message);
    else {
      const prepared = {};
      const published = {};
      const ready = {};
      const artwork = {};
      const dayStart = new Date(localDayStart()).getTime();
      const readyStatuses = new Set(["draft", "ready", "queued", "publishing", "publish_failed", "publish_unknown"]);
      for (const row of pinRows) {
        if (row.pin_type !== "informational") continue;
        if (new Date(row.created_at).getTime() >= dayStart) {
          prepared[row.board_name] = (prepared[row.board_name] || 0) + 1;
        }
        if (readyStatuses.has(row.status) && row.image_url) {
          ready[row.board_name] = (ready[row.board_name] || 0) + 1;
        }
        if (["draft", "ready"].includes(row.status) && !row.image_url) {
          artwork[row.board_name] = (artwork[row.board_name] || 0) + 1;
        }
        const publishedAt = row.status === "manual_published" ? row.manual_published_at : row.published_at;
        if (["manual_published", "published"].includes(row.status)
            && publishedAt && new Date(publishedAt).getTime() >= dayStart) {
          published[row.board_name] = (published[row.board_name] || 0) + 1;
        }
      }
      setTodayCounts(prepared);
      setPublishedTodayCounts(published);
      setReadyCounts(ready);
      setArtworkCounts(artwork);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
    let refreshTimer;
    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => load(), 350);
    };
    const channel = supabase.channel("jrc-finds-admin-boards")
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_board_settings",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "pinterest_pins",
      }, scheduleRefresh)
      .subscribe();
    return () => {
      window.clearTimeout(refreshTimer);
      supabase.removeChannel(channel);
    };
  }, [load]);

  async function saveBoard(board) {
    setBusy(board.board_name);
    setError("");
    setNotice("");
    const daily_target = Number(targets[board.board_name]);
    if (!Number.isInteger(daily_target) || daily_target < 0 || daily_target > 10) {
      setError("Daily target must be a whole number from 0 to 10.");
      setBusy("");
      return;
    }
    const { error: updateError } = await supabase.from("agent_board_settings")
      .update({
        daily_target,
        description: descriptions[board.board_name]?.trim() || "",
        updated_at: new Date().toISOString(),
      })
      .eq("board_name", board.board_name);
    if (updateError) setError(updateError.message);
    else {
      setNotice("Saved " + board.board_name + ". The worker will use the new daily target on its next production pass.");
      await load();
    }
    setBusy("");
  }

  async function addBoard(event) {
    event.preventDefault();
    const board_name = newName.trim();
    const slug = slugify(board_name);
    const daily_target = Number(newTarget);
    if (!board_name || board_name.length > 50) {
      setError("Board name must contain 1–50 characters.");
      return;
    }
    if (!slug) {
      setError("Enter a board name containing letters or numbers.");
      return;
    }
    if (!Number.isInteger(daily_target) || daily_target < 0 || daily_target > 10) {
      setError("Daily target must be a whole number from 0 to 10.");
      return;
    }
    setBusy("new");
    setError("");
    setNotice("");
    const { error: insertError } = await supabase.from("agent_board_settings").insert({
      board_name,
      slug,
      description: newDescription.trim(),
      daily_target,
      is_active: true,
    });
    if (insertError) setError(insertError.message);
    else {
      setNewName("");
      setNewDescription("");
      setNewTarget("2");
      setNotice("Board created. Its public page is available from the JRC Finds boards index.");
      await load();
    }
    setBusy("");
  }

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-5">
          <div>
            <Link to="/admin" className="text-sm font-semibold text-orange-600">JRC FINDS / ADMIN</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">Boards & daily targets</h1>
            <p className="mt-1 text-sm text-stone-500">Manage market boards and the daily publishing target for each board. Market Hunter prepares enough Pins to cover the target and maintain a review queue. The default global preparation allowance is 40 new Pins per day across all boards (configurable by the worker); each board's own target still controls its queue.</p>
          </div>
          <Link to="/admin/agent" className="rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold text-stone-700">Market Hunter</Link>
        </div>
      </header>
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <form onSubmit={addBoard} className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="font-bold text-stone-900">Add a board</h2>
          <p className="mt-1 text-sm text-stone-500">Use a separate board when a product market has a distinct audience or buying purpose.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-stone-700">Board name
              <input value={newName} onChange={(event) => setNewName(event.target.value)} maxLength={50} required placeholder="e.g. Baby Travel Essentials" className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
            </label>
            <label className="text-sm font-medium text-stone-700">Daily Pin target (0–10)
              <input type="number" min="0" max="10" step="1" value={newTarget} onChange={(event) => setNewTarget(event.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
            </label>
            <label className="text-sm font-medium text-stone-700 sm:col-span-2">Description
              <textarea value={newDescription} onChange={(event) => setNewDescription(event.target.value)} rows={2} maxLength={500} placeholder="What kinds of products belong on this board?" className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
            </label>
          </div>
          <button type="submit" disabled={busy === "new"} className="mt-4 rounded-lg bg-orange-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{busy === "new" ? "Creating…" : "Create board"}</button>
        </form>

        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4">
            <div><h2 className="font-bold text-stone-900">Active and existing boards</h2><p className="mt-1 text-xs text-stone-500">Published today is measured against the daily target; the ready queue shows how many unpublished informational Pins are available.</p></div>
            <button onClick={load} disabled={loading} className="text-sm font-semibold text-orange-600">{loading ? "Loading…" : "Refresh"}</button>
          </div>
          {loading ? <p className="p-6 text-sm text-stone-500">Loading boards…</p>
            : boards.length === 0 ? <p className="p-6 text-sm text-stone-500">No boards have been registered yet. Run market research and approve an opportunity, or create the first board above.</p>
            : <div className="divide-y divide-stone-100">
              {boards.map((board) => (
                <article key={board.board_name} className="grid gap-4 p-5 md:grid-cols-[1fr_180px_auto] md:items-end">
                  <div>
                    <h3 className="font-bold text-stone-900">{board.board_name}</h3>
                    <p className="mt-1 text-xs text-stone-500">Public page: <Link to={`/boards/${board.slug}`} target="_blank" className="font-semibold text-orange-600 hover:underline">Open board page ↗</Link></p>
                    <label className="mt-3 block text-sm font-medium text-stone-700">Description
                      <textarea rows={2} value={descriptions[board.board_name] ?? ""} onChange={(event) => setDescriptions((current) => ({ ...current, [board.board_name]: event.target.value }))} className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
                    </label>
                  </div>
                  <div>
                    <label className="text-sm font-medium text-stone-700">Daily target (0–10)
                      <input type="number" min="0" max="10" step="1" value={targets[board.board_name] ?? "2"} onChange={(event) => setTargets((current) => ({ ...current, [board.board_name]: event.target.value }))} className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
                    </label>
                    <p className="mt-2 text-xs font-semibold text-stone-700">Published today: {publishedTodayCounts[board.board_name] || 0} / {board.daily_target}</p>
                    <p className="mt-1 text-xs text-stone-500">Ready to post (with artwork): {readyCounts[board.board_name] || 0}</p>
                    <p className="mt-1 text-xs text-stone-500">Awaiting artwork: {artworkCounts[board.board_name] || 0}</p>
                    <p className="mt-1 text-xs text-stone-500">Prepared today: {todayCounts[board.board_name] || 0}</p>
                  </div>
                  <button onClick={() => saveBoard(board)} disabled={busy === board.board_name} className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 disabled:opacity-50">{busy === board.board_name ? "Saving…" : "Save target"}</button>
                </article>
              ))}
            </div>}
        </section>
      </div>
    </main>
  );
}
