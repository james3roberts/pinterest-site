import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";

export default function PinReview() {
  const [pins, setPins] = useState([]);
  const [forms, setForms] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    const { data, error: queryError } = await supabase.from("pinterest_pins")
      .select("id,title,description,image_url,destination_url,status,created_at,creative_angle,keywords,pin_type")
      .in("status", ["draft", "ready"]).order("created_at", { ascending: false }).limit(100);
    if (queryError) setError(queryError.message); else setPins(data || []);
    setLoading(false);
  }, []);
  useEffect(() => { load(); }, [load]);

  function change(id, field, value) {
    setForms((current) => ({ ...current, [id]: { ...(current[id] || {}), [field]: value } }));
  }
  function value(pin, field) {
    return forms[pin.id]?.[field] ?? pin[field] ?? "";
  }
  async function save(pin, ready = false) {
    const title = value(pin, "title").trim();
    const description = value(pin, "description").trim();
    const image_url = value(pin, "image_url").trim();
    const destination_url = value(pin, "destination_url").trim();
    if (!title || !description) { setError("Every Pin needs a title and description."); return; }
    if (ready && (!image_url || !destination_url)) {
      setError("A Pin cannot be marked ready until it has an image and a destination page or valid affiliate destination.");
      return;
    }
    setBusy(pin.id); setError(""); setNotice("");
    const { error: updateError } = await supabase.from("pinterest_pins").update({
      title, description, image_url: image_url || null, destination_url: destination_url || null,
      status: ready ? "ready" : "draft",
    }).eq("id", pin.id);
    if (updateError) setError(updateError.message);
    else { setNotice(ready ? "Pin approved and marked ready. It has not been published." : "Pin draft saved."); await load(); }
    setBusy("");
  }

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white"><div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5"><div><Link to="/admin" className="text-sm font-semibold text-orange-600">JRC GEAR GUIDE / ADMIN</Link><h1 className="mt-1 text-2xl font-bold text-stone-900">Pin Review & Approval</h1><p className="mt-1 text-sm text-stone-500">Edit drafts, add creative assets, and approve for the publishing queue</p></div><Link to="/admin/product-scout" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold">Product Scout</Link></div></header>
      <div className="mx-auto max-w-7xl space-y-4 px-5 py-8">
        <div className="rounded-xl border border-amber-200 bg-white p-5 text-sm text-stone-600">Marking a Pin ready is an approval step, not publication. Nothing is sent to Pinterest from this page. Use a destination you are authorized to promote, and make sure the required affiliate disclosure appears on the destination page.</div>
        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
        {loading ? <p className="rounded-xl bg-white p-6 text-sm text-stone-500">Loading Pin drafts…</p> : pins.length === 0 ? <p className="rounded-xl bg-white p-6 text-sm text-stone-500">No Pin drafts yet. Use Product Scout to generate five angles for a verified product.</p> : pins.map((pin) => (
          <article key={pin.id} className="rounded-xl border border-stone-200 bg-white p-5">
            <div className="mb-3 flex flex-wrap items-center gap-2"><span className="rounded-full bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600">{pin.status}</span><span className="text-xs text-stone-500">{pin.creative_angle || pin.pin_type || "Pin draft"}</span></div>
            {value(pin, "image_url") && <img src={value(pin, "image_url")} alt={value(pin, "title")} className="mb-4 max-h-96 w-auto rounded-lg border border-stone-200 object-contain" />}
            <div className="grid gap-3 md:grid-cols-2">
              <label className="text-xs font-semibold text-stone-600">Pin title<input value={value(pin, "title")} onChange={(e) => change(pin.id, "title", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              <label className="text-xs font-semibold text-stone-600">Image URL<input value={value(pin, "image_url")} onChange={(e) => change(pin.id, "image_url", e.target.value)} placeholder="Add approved image URL" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              <label className="text-xs font-semibold text-stone-600 md:col-span-2">Description<textarea rows="3" value={value(pin, "description")} onChange={(e) => change(pin.id, "description", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              <label className="text-xs font-semibold text-stone-600 md:col-span-2">Destination URL<input value={value(pin, "destination_url")} onChange={(e) => change(pin.id, "destination_url", e.target.value)} placeholder="JRC guide page or authorized affiliate destination" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
            </div>
            <div className="mt-4 flex flex-wrap gap-2"><button onClick={() => save(pin, false)} disabled={!!busy} className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Save draft</button><button onClick={() => save(pin, true)} disabled={!!busy || pin.status === "ready"} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-40">{busy === pin.id ? "Saving…" : "Approve / mark ready"}</button></div>
          </article>
        ))}
        <button onClick={load} className="rounded-lg border border-stone-300 bg-white px-4 py-2 text-sm font-semibold">Refresh drafts</button>
      </div>
    </main>
  );
}
