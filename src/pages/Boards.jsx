import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { supabase } from "../lib/supabaseClient";
import { withPostedPins } from "../lib/liveBoards";

const BOARD_PIN_PAGE_SIZE = 24;
const BOARD_DIRECTORY_PAGE_SIZE = 100;

export default function Boards() {
  const { slug } = useParams();
  const [boards, setBoards] = useState([]);
  const [hasMoreBoards, setHasMoreBoards] = useState(false);
  const [loadingMoreBoards, setLoadingMoreBoards] = useState(false);
  const [board, setBoard] = useState(null);
  const [pins, setPins] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMorePins, setHasMorePins] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      setHasMorePins(false);
      if (!slug) {
        const { data, error: queryError } = await supabase
          .from("agent_board_settings")
          .select("board_name,slug,description")
          .eq("is_active", true)
          .order("board_name", { ascending: true })
          .order("slug", { ascending: true })
          .range(0, BOARD_DIRECTORY_PAGE_SIZE - 1);
        if (!active) return;
        if (queryError) setError("Boards could not be loaded right now.");
        else {
          const live = await withPostedPins(supabase, data).catch(() => null);
          if (!active) return;
          if (!live) setError("Boards could not be loaded right now.");
          else setBoards(live);
          setHasMoreBoards(false);
        }
        setLoading(false);
        return;
      }

      const { data: boardData, error: boardError } = await supabase
        .from("agent_board_settings")
        .select("board_name,slug,description")
        .eq("slug", slug)
        .eq("is_active", true)
        .maybeSingle();
      if (!active) return;
      if (boardError || !boardData) {
        setError("This board could not be found.");
        setLoading(false);
        return;
      }
      setBoard(boardData);
      const { data: pinData, error: pinError } = await supabase
        .from("pinterest_pins")
        .select("id,title,description,image_url,destination_url,pin_type,pinterest_url,manual_pinterest_url,created_at")
        .eq("board_name", boardData.board_name)
        .in("status", ["published", "manual_published"])
        .not("image_url", "is", null)
        .order("created_at", { ascending: false })
        .order("id", { ascending: true })
        .range(0, BOARD_PIN_PAGE_SIZE - 1);
      if (!active) return;
      if (pinError) setError("Published Pins could not be loaded right now.");
      else {
        setPins(pinData || []);
        setHasMorePins((pinData || []).length === BOARD_PIN_PAGE_SIZE);
      }
      setLoading(false);
    }
    load();
    let refreshTimer;
    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(load, 350);
    };
    const channel = supabase.channel("jrc-finds-board-page-" + (slug || "directory"))
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_board_settings",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "pinterest_pins",
      }, () => { if (slug) scheduleRefresh(); })
      .subscribe();
    return () => {
      active = false;
      window.clearTimeout(refreshTimer);
      supabase.removeChannel(channel);
    };
  }, [slug]);

  async function loadMoreBoards() {
    if (loadingMoreBoards || !hasMoreBoards) return;
    setLoadingMoreBoards(true);
    const offset = boards.length;
    const { data, error: queryError } = await supabase
      .from("agent_board_settings")
      .select("board_name,slug,description")
      .eq("is_active", true)
      .order("board_name", { ascending: true })
      .order("slug", { ascending: true })
      .range(offset, offset + BOARD_DIRECTORY_PAGE_SIZE - 1);
    if (queryError) {
      setError("More boards could not be loaded right now.");
    } else {
      setBoards((current) => {
        const known = new Set(current.map((item) => item.slug));
        return [...current, ...(data || []).filter((item) => !known.has(item.slug))];
      });
      setHasMoreBoards((data || []).length === BOARD_DIRECTORY_PAGE_SIZE);
    }
    setLoadingMoreBoards(false);
  }

  async function loadMorePins() {
    if (!board || loadingMore || !hasMorePins) return;
    setLoadingMore(true);
    const offset = pins.length;
    const { data, error: queryError } = await supabase
      .from("pinterest_pins")
      .select("id,title,description,image_url,destination_url,pin_type,pinterest_url,manual_pinterest_url,created_at")
      .eq("board_name", board.board_name)
      .in("status", ["published", "manual_published"])
      .not("image_url", "is", null)
      .order("created_at", { ascending: false })
      .order("id", { ascending: true })
      .range(offset, offset + BOARD_PIN_PAGE_SIZE - 1);
    if (queryError) {
      setError("More published Pins could not be loaded right now.");
    } else {
      setPins((current) => {
        const known = new Set(current.map((pin) => pin.id));
        return [...current, ...(data || []).filter((pin) => !known.has(pin.id))];
      });
      setHasMorePins((data || []).length === BOARD_PIN_PAGE_SIZE);
    }
    setLoadingMore(false);
  }

  if (loading) {
    return <p className="mx-auto max-w-6xl px-6 py-20 text-stone-500">Loading boards…</p>;
  }
  if (error) {
    return <div className="mx-auto max-w-6xl px-6 py-20"><p role="alert" className="text-red-700">{error}</p><Link to="/boards" className="mt-4 inline-block font-semibold text-orange-600">Browse boards</Link></div>;
  }

  if (!slug) {
    return (
      <main className="mx-auto max-w-7xl px-6 py-16">
        <p className="font-semibold uppercase tracking-widest text-orange-600">Explore JRC Finds</p>
        <h1 className="mt-2 text-4xl font-bold">Browse product markets</h1>
        <p className="mt-4 max-w-3xl text-stone-600">Each board focuses on a distinct product market. New boards are added when research identifies a worthwhile area to explore.</p>
        {boards.length === 0 ? <p className="mt-10 text-stone-500">Boards are being prepared. Check back soon.</p> : (
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {boards.map((item) => (
              <Link key={item.slug} to={`/boards/${item.slug}`} className="rounded-xl border border-stone-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md">
                <h2 className="text-lg font-bold text-stone-900">{item.board_name}</h2>
                <p className="mt-2 text-sm leading-relaxed text-stone-600">{item.description}</p>
                <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">Explore board →</p>
              </Link>
            ))}
          </div>
        )}
        {hasMoreBoards && (
          <div className="mt-8 flex justify-center">
            <button
              type="button"
              onClick={loadMoreBoards}
              disabled={loadingMoreBoards}
              className="rounded-lg border border-stone-300 bg-white px-5 py-3 text-sm font-semibold text-stone-700 transition hover:bg-stone-50 disabled:cursor-wait disabled:opacity-60"
            >
              {loadingMoreBoards ? "Loading more…" : "Load more boards"}
            </button>
          </div>
        )}
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-16">
      <Link to="/boards" className="text-sm font-semibold text-orange-600 hover:text-orange-700">← All boards</Link>
      <p className="mt-8 font-semibold uppercase tracking-widest text-orange-600">JRC Finds board</p>
      <h1 className="mt-2 text-4xl font-bold">{board?.board_name}</h1>
      <p className="mt-4 max-w-3xl text-stone-600">{board?.description}</p>
      {pins.length === 0 ? (
        <p className="mt-10 rounded-xl border border-stone-200 bg-white p-8 text-stone-600">This board is being prepared. Published finds will appear here automatically.</p>
      ) : (
        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {pins.map((pin) => (
            <article key={pin.id} className="overflow-hidden rounded-xl border border-stone-200 bg-white">
              {pin.image_url && <img src={pin.image_url} alt={pin.title} loading="lazy" className="aspect-[2/3] w-full object-cover" />}
              <div className="p-5">
                <h2 className="font-bold text-stone-900">{pin.title}</h2>
                {pin.description && <p className="mt-2 text-sm leading-relaxed text-stone-600">{pin.description}</p>}
                {pin.destination_url && (
                  <>
                    <a href={pin.destination_url} target="_blank" rel={String(pin.destination_url).startsWith(`${window.location.origin}/guides/`) ? "noreferrer" : "sponsored nofollow noopener noreferrer"} className="mt-4 inline-block rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-700">{String(pin.destination_url).startsWith(`${window.location.origin}/guides/`) ? "Read guide →" : "View product →"}</a>
                    {!String(pin.destination_url).startsWith(`${window.location.origin}/guides/`) && <p className="mt-2 text-xs leading-relaxed text-stone-500">Some links may be affiliate links. If you buy through them, JRC may earn a commission at no extra cost to you.</p>}
                  </>
                )}
                {(pin.manual_pinterest_url || pin.pinterest_url) && <a href={pin.manual_pinterest_url || pin.pinterest_url} target="_blank" rel="noreferrer" className="mt-4 block text-sm font-semibold text-orange-600 hover:underline">View on Pinterest →</a>}
              </div>
            </article>
          ))}
        </div>
      )}
      {hasMorePins && (
        <div className="mt-8 flex justify-center">
          <button
            type="button"
            onClick={loadMorePins}
            disabled={loadingMore}
            className="rounded-lg border border-stone-300 bg-white px-5 py-3 text-sm font-semibold text-stone-700 transition hover:bg-stone-50 disabled:cursor-wait disabled:opacity-60"
          >
            {loadingMore ? "Loading more…" : "Load more Pins"}
          </button>
        </div>
      )}
      <p className="mt-10 text-xs text-stone-500">Some photos provided by <a href="https://pixabay.com" target="_blank" rel="noreferrer" className="underline">Pixabay</a>.</p>
    </main>
  );
}
