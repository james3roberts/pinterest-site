import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import PostedPins from "./PostedPins";
import { clearDraft, loadDraft, saveDraft } from "../../lib/cardDraft";
import { uploadPinImage } from "../../lib/uploadPinImage";
import { imagePrompt, readAmazonUrl, readPinUrl, todaysCards } from "../../lib/today";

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
  const [button, setButton] = useState("Copy");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setButton("Copied ✓");
    } catch {
      setButton("Press and hold the text");
    }
  }
  return (
    <div className="rounded-lg border border-stone-300 p-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase text-stone-500">{label}</span>
        <button type="button" onClick={copy} className="min-h-11 rounded-lg bg-stone-900 px-4 text-sm font-semibold text-white">{button}</button>
      </div>
      <p className="mt-2 select-all whitespace-pre-wrap break-words text-sm text-stone-900">{text}</p>
    </div>
  );
}

function Card({ category, rank, idea, onDone }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [pinUrl, setPinUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [amazon, setAmazon] = useState("");
  const product = readAmazonUrl(amazon);
  const guide = idea.guide ? `${window.location.origin}/guides/${idea.guide}` : "";
  const link = product || guide;
  const [restored, setRestored] = useState(false);

  // Bring back the picture and links after leaving the page.
  useEffect(() => {
    let active = true;
    loadDraft(idea.title).then((draft) => {
      if (!active) return;
      if (draft?.image?.bytes?.byteLength) {
        const saved = new File([draft.image.bytes], "pin", { type: draft.image.type });
        setFile(saved);
        setPreview(URL.createObjectURL(saved));
      }
      if (draft?.amazon) setAmazon(draft.amazon);
      if (draft?.pinUrl) setPinUrl(draft.pinUrl);
      setRestored(true);
    });
    return () => { active = false; };
  }, [idea.title]);

  useEffect(() => {
    if (!restored) return;
    // Save the picture's actual contents; a saved file reference can come back empty on phones.
    (file ? file.arrayBuffer() : Promise.resolve(null))
      .then((bytes) => saveDraft(idea.title, { image: bytes && { bytes, type: file.type }, amazon, pinUrl }))
      .catch(() => {});
  }, [restored, file, amazon, pinUrl, idea.title]);

  function typeAmazon(value) {
    // A Pin link pasted in the wrong box moves to the right one.
    if (readPinUrl(value)) {
      setPinUrl(value);
      setAmazon("");
    } else {
      setAmazon(value);
    }
    setError("");
  }
  const description = `${idea.description}\n\n${idea.tags}`;

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  async function choose(event) {
    const picked = event.target.files?.[0];
    if (!picked) return;
    try {
      const copy = new File([await picked.arrayBuffer()], picked.name, { type: picked.type });
      setFile(copy);
      setPreview(URL.createObjectURL(copy));
      setError("");
    } catch {
      setError("Could not read that picture. Choose it again.");
    }
  }

  async function saveRow(fields) {
    const { data: existing, error: findError } = await supabase.from("pinterest_pins")
      .select("id").eq("title", idea.title).eq("status", "draft").limit(1);
    if (findError) throw findError;
    const row = {
      title: idea.title, description, board_name: idea.board, destination_url: link,
      pin_type: "informational", creative_angle: `Buying tips — ${category.name}`, keywords: [category.name], ...fields,
    };
    const query = existing?.length
      ? supabase.from("pinterest_pins").update(row).eq("id", existing[0].id)
      : supabase.from("pinterest_pins").insert(row);
    const { error: saveError } = await query;
    if (saveError) throw saveError;
  }

  async function post() {
    const pin = pinUrl.trim() ? readPinUrl(pinUrl) : null;
    if (pinUrl.trim() && !pin) return setError("That is not a Pinterest Pin link. Fix it or clear the box.");
    if (amazon.trim() && !product) return setError("That is not an Amazon link.");
    if (!link) return setError("Paste an Amazon link first.");
    setBusy(true);
    setError("");
    try {
      let imageUrl = null;
      if (file) imageUrl = await uploadPinImage(file, idea.title);
      await saveRow({
        image_url: imageUrl, status: "manual_published", manual_published_at: new Date().toISOString(),
        manual_pinterest_url: pin?.url ?? null, pinterest_pin_id: pin?.id ?? null,
      });
      await clearDraft(idea.title);
      await onDone();
    } catch (problem) {
      setError("Could not save: " + problem.message);
      setBusy(false);
    }
  }

  async function skip() {
    if (!window.confirm("Skip this idea for good?")) return;
    try {
      await saveRow({ status: "rejected" });
      await clearDraft(idea.title);
      await onDone();
    } catch (problem) {
      setError("Could not skip: " + problem.message);
    }
  }

  return (
    <article className="space-y-3 rounded-xl border border-stone-300 bg-white p-3">
      <h2 className="text-lg font-bold text-stone-900">#{rank} {category.name}{category.rise != null ? ` · clicks up ${category.rise}%` : ""}</h2>
      <CopyBox label="1. Image prompt for ChatGPT" text={imagePrompt(idea)} />
      <label className="block rounded-lg border border-dashed border-stone-400 p-3 text-sm font-semibold">
        2. Add the finished image
        <input type="file" accept="image/png,image/jpeg" onChange={choose} className="mt-2 block w-full" />
      </label>
      {preview && <img src={preview} alt="Your new Pin" className="mx-auto max-h-96 rounded-lg" />}
      <CopyBox label="3. Title" text={idea.title} />
      <CopyBox label="4. Description + hashtags" text={description} />
      <div className="space-y-2 rounded-lg border border-stone-300 p-3">
        <a href={`https://www.amazon.com/s?k=${encodeURIComponent(idea.search)}`} target="_blank" rel="noopener noreferrer"
          className="block min-h-11 py-2 text-sm font-semibold underline">Find {idea.search} on Amazon ↗</a>
        <input value={amazon} onChange={(e) => typeAmazon(e.target.value)} placeholder="Paste the product's Amazon link"
          className="min-h-11 w-full rounded-lg border border-stone-300 px-3 text-base" />
      </div>
      {link ? <CopyBox label="5. Link" text={link} /> : <p className="text-sm text-stone-600">5. Link: paste an Amazon link above.</p>}
      <CopyBox label="6. Board" text={idea.board} />
      <input value={pinUrl} onChange={(e) => setPinUrl(e.target.value)} placeholder="7. Pin link (you can add it later)"
        className="min-h-11 w-full rounded-lg border border-stone-300 px-3 text-base" />
      {error && <p className="text-sm text-red-700">{error}</p>}
      <button type="button" disabled={busy} onClick={post} className="min-h-11 w-full rounded-lg bg-emerald-700 font-bold text-white">{busy ? "Saving…" : "I posted it"}</button>
      <button type="button" disabled={busy} onClick={skip} className="min-h-11 w-full rounded-lg border border-red-300 text-sm font-semibold text-red-700">Skip this idea</button>
    </article>
  );
}

export default function Today() {
  const [state, setState] = useState({ cards: [], posted: 0, loading: true, error: "" });

  const load = useCallback(async () => {
    try {
      const file = supabase.storage.from("jrc-pins").getPublicUrl("trends/shopping.json").data.publicUrl;
      const response = await fetch(`${file}?t=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) throw new Error("No trend list yet. Check that the program on your computer is running.");
      const trends = await response.json();
      const pins = await readAll(() => supabase.from("pinterest_pins")
        .select("title,keywords,manual_published_at,created_at").in("status", ["manual_published", "published", "rejected"]).order("id"));
      const history = pins.map((pin) => ({
        title: pin.title, category: pin.keywords?.[0] || "",
        when: Date.parse(pin.manual_published_at || pin.created_at) || 0,
      }));
      const names = new Set(trends.categories.map((item) => item.name));
      const today = new Date().toDateString();
      const posted = pins.filter((pin) => names.has(pin.keywords?.[0]) && pin.manual_published_at
        && new Date(pin.manual_published_at).toDateString() === today).length;
      setState({
        cards: todaysCards(trends.categories, history, posted), posted, loading: false, error: "",
        trending: trends.categories, updated: trends.updated,
      });
    } catch (problem) {
      setState({ cards: [], posted: 0, loading: false, error: problem.message });
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  return (
    <main className="mx-auto max-w-xl space-y-5 p-4">
      <header>
        <Link to="/admin" className="inline-block py-2 text-sm font-semibold underline">← Admin home</Link>
        <h1 className="text-2xl font-bold text-stone-900">Today’s Pins</h1>
        {!state.loading && <p className="text-sm text-stone-600">{state.posted} of 3 posted today</p>}
        {state.updated && <p className="text-sm text-stone-500">Pinterest trends checked {new Date(state.updated).toLocaleString()}</p>}
        {state.updated && Date.now() - Date.parse(state.updated) > 2 * 86400000 && <p className="text-sm font-semibold text-red-700">This list is old. Check that the program on your computer is running.</p>}
      </header>
      {state.loading && <p>Loading…</p>}
      {state.error && <p className="text-red-700">Could not load: {state.error}</p>}
      {!state.loading && !state.error && !state.cards.length && <p>{state.posted >= 3 ? "Done for today." : "No new cards right now."}</p>}
      {state.cards.map((card) => <Card key={card.idea.title} {...card} onDone={load} />)}
      {state.trending && (
        <details className="rounded-lg border border-stone-300 p-3">
          <summary className="min-h-11 cursor-pointer text-sm font-semibold">Top {state.trending.length} trending now</summary>
          <ol className="list-decimal pl-5 text-sm">
            {state.trending.map((item) => <li key={item.name}>{item.name}{item.rise != null ? `, clicks up ${item.rise}%` : ""}</li>)}
          </ol>
        </details>
      )}
      <PostedPins refresh={state} />
      <Link to="/admin/pins" className="block text-center text-sm text-stone-500 underline">Numbers and old tools</Link>
    </main>
  );
}
