import { useCallback, useEffect, useState } from "react";
import { supabase } from "../../lib/supabaseClient";
import { readPinUrl } from "../../lib/today";
import { uploadPinImage } from "../../lib/uploadPinImage";

function Row({ pin, onSaved }) {
  const [url, setUrl] = useState(pin.manual_pinterest_url || "");
  const [file, setFile] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function save() {
    const link = url.trim() ? readPinUrl(url) : null;
    if (url.trim() && !link) return setMessage("That is not a Pinterest Pin link.");
    if (!link && !file) return setMessage("Add a link or a picture first.");
    setBusy(true);
    setMessage("");
    try {
      const changes = {};
      if (link) Object.assign(changes, { manual_pinterest_url: link.url, pinterest_pin_id: link.id });
      if (file) changes.image_url = await uploadPinImage(file, pin.title);
      const { data, error } = await supabase.from("pinterest_pins").update(changes)
        .eq("id", pin.id).eq("status", "manual_published").select("id");
      if (error) throw error;
      if (!data?.length) throw new Error("The Pin was not updated. Refresh and try again.");
      setFile(null);
      setMessage("Saved ✓");
      await onSaved();
    } catch (problem) {
      setMessage("Could not save: " + problem.message);
    }
    setBusy(false);
  }

  const missing = [!pin.image_url && "picture", !pin.manual_pinterest_url && "link"].filter(Boolean);
  return (
    <details className="rounded-lg border border-stone-300 p-3">
      <summary className="min-h-11 cursor-pointer text-sm font-semibold">
        {pin.title} <span className="font-normal text-stone-500">{missing.length ? `(needs ${missing.join(" and ")})` : "✓"}</span>
      </summary>
      <div className="mt-2 space-y-3">
        {pin.image_url && <img src={pin.image_url} alt={pin.title} className="mx-auto max-h-48 rounded-lg" />}
        <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Pin link"
          className="min-h-11 w-full rounded-lg border border-stone-300 px-3 text-base" />
        <label className="block text-sm">{pin.image_url ? "Replace picture" : "Add picture"}
          <input type="file" accept="image/png,image/jpeg" onChange={(e) => setFile(e.target.files?.[0] || null)} className="mt-1 block w-full" />
        </label>
        <button type="button" disabled={busy} onClick={save} className="min-h-11 w-full rounded-lg bg-stone-900 text-sm font-semibold text-white">{busy ? "Saving…" : "Save"}</button>
        {message && <p className="text-sm">{message}</p>}
      </div>
    </details>
  );
}

export default function PostedPins({ refresh }) {
  const [pins, setPins] = useState([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const result = await supabase.from("pinterest_pins")
      .select("id,title,image_url,manual_pinterest_url").eq("status", "manual_published")
      .order("manual_published_at", { ascending: false }).limit(30);
    setError(result.error?.message || "");
    setPins(result.data || []);
  }, []);

  useEffect(() => { load(); }, [load, refresh]);

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-bold text-stone-900">Posted Pins</h2>
      {error && <p className="text-sm text-red-700">Could not load: {error}</p>}
      {!error && !pins.length && <p className="text-sm text-stone-600">Nothing posted yet.</p>}
      {pins.map((pin) => <Row key={pin.id} pin={pin} onSaved={load} />)}
    </section>
  );
}
