import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import {
  buildManualPinFields, extractPinterestPinId, hasVerifiedOriginalArtworkProvenance,
  hasVerifiedPhotoProvenance, isInformationalPin,
} from "../../lib/manualPin";

async function readAll(build) {
  const rows = [];
  for (let offset = 0; ; offset += 500) {
    const { data, error } = await build().range(offset, offset + 499);
    if (error) throw error;
    rows.push(...(data || []));
    if ((data || []).length < 500) return rows;
  }
}

function CopyBox({ label, text }) {
  const [state, setState] = useState("Copy");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied ✓");
    } catch {
      setState("Press and hold the text to copy");
    }
  }
  if (!text) return null;
  return (
    <div className="rounded-lg border border-stone-300 p-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase text-stone-500">{label}</span>
        <button type="button" onClick={copy} className="min-h-11 rounded-lg bg-stone-900 px-4 text-sm font-semibold text-white">{state}</button>
      </div>
      <p className="mt-2 select-all whitespace-pre-wrap break-words text-sm text-stone-900">{text}</p>
    </div>
  );
}

async function saveImage(url) {
  try {
    const blob = await (await fetch(url)).blob();
    const file = new File([blob], "jrc-pin.png", { type: "image/png" });
    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file] });
      return;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = file.name;
    link.click();
    URL.revokeObjectURL(link.href);
  } catch (error) {
    if (error?.name !== "AbortError") window.open(url, "_blank", "noopener");
  }
}

export default function PostingKit() {
  const [pins, setPins] = useState([]);
  const [urls, setUrls] = useState({});
  const [message, setMessage] = useState("Loading…");

  const load = useCallback(async () => {
    try {
      const ready = await readAll(() => supabase.from("pinterest_pins")
        .select("id,title,description,keywords,image_url,destination_url,board_name,pin_type,daily_slot")
        .eq("status", "ready").order("created_at", { ascending: true }));
      const media = await readAll(() => supabase.from("media_assets")
        .select("public_url,alt_text").eq("bucket", "jrc-pins").order("id", { ascending: true }));
      const verified = new Set(media
        .filter((row) => hasVerifiedPhotoProvenance(row.alt_text) || hasVerifiedOriginalArtworkProvenance(row.alt_text))
        .map((row) => row.public_url));
      const usable = ready.filter((pin) => verified.has(pin.image_url));
      setPins(usable);
      setMessage(usable.length ? "" : "Nothing to post. Approve Pins on the review page first.");
    } catch (error) {
      setPins([]);
      setMessage("Could not load approved Pins: " + error.message);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function markPosted(pin) {
    const url = (urls[pin.id] || "").trim();
    const pinterestId = extractPinterestPinId(url);
    if (!pinterestId) {
      window.alert("Paste the Pin's address, like https://www.pinterest.com/pin/123456789/");
      return;
    }
    const { data, error } = await supabase.from("pinterest_pins").update({
      status: "manual_published", manual_published_at: new Date().toISOString(),
      manual_pinterest_url: url, pinterest_pin_id: pinterestId,
    }).eq("id", pin.id).eq("status", "ready").select("id").maybeSingle();
    if (error || !data) window.alert("Could not record it: " + (error?.message || "this Pin already changed. Refresh."));
    else await load();
  }

  const boards = pins.reduce((groups, pin) => {
    (groups[pin.board_name || "No board"] ||= []).push(pin);
    return groups;
  }, {});

  return (
    <main className="mx-auto max-w-xl space-y-6 p-4">
      <header>
        <Link to="/admin/pins" className="text-sm underline">← Review Pins</Link>
        <h1 className="mt-2 text-2xl font-bold text-stone-900">Ready to post ({pins.length})</h1>
        {message && <p className="mt-2 text-sm text-stone-600">{message}</p>}
      </header>
      {Object.entries(boards).sort(([a], [b]) => a.localeCompare(b)).map(([board, boardPins]) => (
        <section key={board} className="space-y-4">
          <h2 className="border-b border-stone-300 pb-1 text-lg font-bold">{board} ({boardPins.length})</h2>
          <CopyBox label="Board name" text={board} />
          {boardPins.map((pin) => {
            const fields = buildManualPinFields({
              title: pin.title, description: pin.description, keywords: pin.keywords,
              destinationUrl: pin.destination_url, boardName: board, informational: isInformationalPin(pin),
            });
            return (
              <article key={pin.id} className="space-y-3 rounded-xl border border-stone-200 p-3">
                <img src={pin.image_url} alt={pin.title} className="mx-auto max-h-96 rounded-lg" />
                <button type="button" onClick={() => saveImage(pin.image_url)} className="min-h-11 w-full rounded-lg border border-stone-900 text-sm font-semibold">Save image</button>
                <CopyBox label="Title" text={fields.title} />
                <CopyBox label="Description + hashtags" text={[fields.description, fields.hashtags].filter(Boolean).join("\n\n")} />
                <CopyBox label="Link" text={fields.destination} />
                <input value={urls[pin.id] || ""} onChange={(e) => setUrls({ ...urls, [pin.id]: e.target.value })}
                  placeholder="After posting, paste the Pin URL" className="min-h-11 w-full rounded-lg border border-stone-300 px-3 text-base" />
                <button type="button" onClick={() => markPosted(pin)} className="min-h-11 w-full rounded-lg bg-emerald-700 text-sm font-bold text-white">Mark as posted</button>
              </article>
            );
          })}
        </section>
      ))}
    </main>
  );
}
