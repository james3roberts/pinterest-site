import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { amazonProductAsin } from "../../lib/productEvidence";

const EMPTY = {
  product_title: "", brand: "", amazon_url: "", listing_evidence_url: "",
  price: "", rating: "", review_count: "", research_notes: "",
};

function asOptionalNumber(value) {
  if (value === "" || value == null) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function money(value) {
  return value == null ? "Price not recorded" : new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD",
  }).format(Number(value));
}

export default function ProductScout() {
  const [candidates, setCandidates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const { data, error: queryError } = await supabase
      .from("agent_product_candidates")
      .select("id,opportunity_id,research_item_id,product_title,brand,marketplace,amazon_search_url,amazon_url,asin,price,rating,review_count,listing_evidence_url,listing_verified_at,status,research_notes,created_at")
      .order("created_at", { ascending: false })
      .limit(60);
    if (queryError) setError(queryError.message);
    else setCandidates(data || []);
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  function startEditing(candidate) {
    setNotice("");
    setError("");
    setEditing(candidate.id);
    setForm({
      product_title: candidate.product_title || "",
      brand: candidate.brand || "",
      amazon_url: candidate.amazon_url || "",
      listing_evidence_url: candidate.listing_evidence_url || candidate.amazon_url || "",
      price: candidate.price == null ? "" : String(candidate.price),
      rating: candidate.rating == null ? "" : String(candidate.rating),
      review_count: candidate.review_count == null ? "" : String(candidate.review_count),
      research_notes: candidate.research_notes || "",
    });
  }

  async function save(candidate, verify) {
    setSaving(candidate.id);
    setNotice("");
    setError("");
    const asin = amazonProductAsin(form.amazon_url);
    const evidenceAsin = amazonProductAsin(form.listing_evidence_url);
    if (!form.product_title.trim()) {
      setError("Add the exact product title shown on the listing.");
      setSaving("");
      return;
    }
    if (!asin) {
      setError("The product URL must be an HTTPS Amazon.com product page with a valid ASIN.");
      setSaving("");
      return;
    }
    if (verify && (!evidenceAsin || evidenceAsin !== asin)) {
      setError("To verify, the evidence URL must be the same Amazon listing and ASIN as the product URL.");
      setSaving("");
      return;
    }
    const price = asOptionalNumber(form.price);
    const rating = asOptionalNumber(form.rating);
    const reviewCount = asOptionalNumber(form.review_count);
    if (price != null && price < 0) {
      setError("Price cannot be negative.");
      setSaving("");
      return;
    }
    if (rating != null && (rating < 0 || rating > 5)) {
      setError("Rating must be between 0 and 5.");
      setSaving("");
      return;
    }
    if (reviewCount != null && (!Number.isInteger(reviewCount) || reviewCount < 0)) {
      setError("Review count must be a whole number of zero or more.");
      setSaving("");
      return;
    }

    const patch = {
      product_title: form.product_title.trim(),
      brand: form.brand.trim() || null,
      amazon_url: form.amazon_url.trim(),
      asin,
      listing_evidence_url: form.listing_evidence_url.trim() || null,
      price,
      rating,
      review_count: reviewCount,
      research_notes: form.research_notes.trim() || null,
      status: verify ? "verified" : "researching",
      listing_verified_at: verify ? new Date().toISOString() : null,
    };
    const { error: updateError } = await supabase
      .from("agent_product_candidates")
      .update(patch)
      .eq("id", candidate.id);
    if (updateError) {
      setError(updateError.message);
      setSaving("");
      return;
    }

    if (verify) {
      const input = candidate.opportunity_id
        ? { opportunity_id: candidate.opportunity_id, requested_from: "manual_listing_verification" }
        : candidate.research_item_id
          ? { research_item_id: candidate.research_item_id, requested_from: "manual_listing_verification" }
          : null;
      if (input) {
        const { error: taskError } = await supabase.from("agent_tasks").insert({
          task_type: "product_scout",
          status: "pending",
          input,
        });
        if (taskError) {
          setNotice("Listing saved as verified. The commercial Pin-draft refresh could not be queued: " + taskError.message);
        } else {
          setNotice("Listing verified. Save-first informational Pins can be prepared; commercial Pins, product photos, and destination links remain deferred until JRC's affiliate integration is authorized.");
        }
      } else {
        setNotice("Listing saved as verified. No linked research record was available to queue draft creation.");
      }
    } else {
      setNotice("Research details saved. This candidate is not verified and cannot create commercial Pins yet.");
    }
    setEditing(null);
    setSaving("");
    await load();
  }

  const needsReview = candidates.filter((item) => item.status !== "verified" && item.status !== "pin_drafts_created").length;
  const verified = candidates.filter((item) => item.listing_verified_at && item.asin).length;

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-5">
          <div>
            <Link to="/admin/agent" className="text-sm font-semibold text-orange-600">JRC MARKET HUNTER</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">Product listing review</h1>
            <p className="mt-1 text-sm text-stone-500">Turn promising search leads into verified product candidates.</p>
          </div>
          <Link to="/admin/mobile" className="rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold text-stone-700">Phone view</Link>
        </div>
      </header>

      <div className="mx-auto max-w-6xl space-y-5 px-4 py-6">
        <section className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-stone-200 bg-white p-4"><p className="text-sm text-stone-500">Candidates</p><p className="mt-1 text-2xl font-bold">{candidates.length}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-4"><p className="text-sm text-stone-500">Need listing review</p><p className="mt-1 text-2xl font-bold">{needsReview}</p></div>
          <div className="rounded-xl border border-stone-200 bg-white p-4"><p className="text-sm text-stone-500">Verified listings</p><p className="mt-1 text-2xl font-bold">{verified}</p></div>
        </section>

        <section className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          Verify the exact live Amazon listing yourself before marking it verified. Pinterest trend data and Amazon search results are discovery signals, not product evidence. This screen records listing evidence only. It does not attach product photos, Pin destinations, affiliate links, or publish Pins.
        </section>

        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        <section className="overflow-hidden rounded-xl border border-stone-200 bg-white">
          <div className="flex items-center justify-between border-b border-stone-100 px-4 py-4">
            <div><h2 className="font-bold text-stone-900">Product candidates</h2><p className="text-xs text-stone-500">Newest first · maximum 60 shown</p></div>
            <button onClick={load} className="text-sm font-semibold text-orange-600">Refresh</button>
          </div>
          {loading ? <p className="p-6 text-sm text-stone-500">Loading candidates…</p>
            : candidates.length === 0 ? <div className="p-8 text-center"><p className="font-semibold text-stone-800">No product candidates yet</p><p className="mt-1 text-sm text-stone-500">Run Pinterest discovery in Market Hunter. Qualified product-intent searches will appear here.</p></div>
            : <div className="divide-y divide-stone-100">
              {candidates.map((candidate) => (
                <article key={candidate.id} className="space-y-3 p-4">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={`rounded-full px-2 py-1 text-xs font-semibold ${candidate.listing_verified_at ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>{candidate.listing_verified_at ? "Listing verified" : "Needs listing review"}</span>
                        <span className="text-xs text-stone-400">{candidate.marketplace || "Amazon"}</span>
                      </div>
                      <h3 className="mt-2 font-bold text-stone-900">{candidate.product_title}</h3>
                      <p className="mt-1 text-sm text-stone-500">{candidate.brand || "Brand not recorded"} · {money(candidate.price)} · {candidate.rating == null ? "No rating recorded" : `${candidate.rating}/5`} · {candidate.review_count == null ? "No review count" : `${candidate.review_count.toLocaleString()} reviews`}</p>
                      {candidate.asin && <p className="mt-1 text-xs text-stone-400">ASIN: {candidate.asin}</p>}
                      {candidate.listing_verified_at && <p className="mt-1 text-xs text-emerald-700">Checked {new Date(candidate.listing_verified_at).toLocaleString()}</p>}
                    </div>
                    <div className="flex shrink-0 flex-wrap gap-2">
                      {candidate.amazon_search_url && <a href={candidate.amazon_search_url} target="_blank" rel="noreferrer" className="rounded-lg border border-stone-300 px-3 py-2 text-xs font-semibold text-stone-700">Open search</a>}
                      {candidate.amazon_url && <a href={candidate.amazon_url} target="_blank" rel="noreferrer" className="rounded-lg border border-stone-300 px-3 py-2 text-xs font-semibold text-stone-700">Open listing</a>}
                      <button onClick={() => startEditing(candidate)} className="rounded-lg bg-orange-600 px-3 py-2 text-xs font-bold text-white">{candidate.listing_verified_at ? "Edit evidence" : "Review listing"}</button>
                    </div>
                  </div>

                  {editing === candidate.id && (
                    <div className="grid gap-3 rounded-lg border border-orange-200 bg-orange-50/50 p-4 sm:grid-cols-2">
                      <label className="text-sm font-medium text-stone-700 sm:col-span-2">Exact product title
                        <input value={form.product_title} onChange={(event) => setForm({ ...form, product_title: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700">Brand
                        <input value={form.brand} onChange={(event) => setForm({ ...form, brand: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700">Current price (USD)
                        <input type="number" min="0" step="0.01" value={form.price} onChange={(event) => setForm({ ...form, price: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700">Rating (0–5)
                        <input type="number" min="0" max="5" step="0.1" value={form.rating} onChange={(event) => setForm({ ...form, rating: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700">Review count
                        <input type="number" min="0" step="1" value={form.review_count} onChange={(event) => setForm({ ...form, review_count: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700 sm:col-span-2">Exact Amazon product URL
                        <input type="url" value={form.amazon_url} onChange={(event) => setForm({ ...form, amazon_url: event.target.value })} placeholder="https://www.amazon.com/dp/..." className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700 sm:col-span-2">Listing evidence URL (must match the same ASIN)
                        <input type="url" value={form.listing_evidence_url} onChange={(event) => setForm({ ...form, listing_evidence_url: event.target.value })} placeholder="Paste the listing page you checked" className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <label className="text-sm font-medium text-stone-700 sm:col-span-2">Research notes (optional)
                        <textarea rows={2} value={form.research_notes} onChange={(event) => setForm({ ...form, research_notes: event.target.value })} className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2" />
                      </label>
                      <div className="flex flex-wrap gap-2 sm:col-span-2">
                        <button disabled={saving === candidate.id} onClick={() => save(candidate, false)} className="rounded-lg border border-stone-300 bg-white px-4 py-2 text-sm font-semibold text-stone-700 disabled:opacity-50">{saving === candidate.id ? "Saving…" : "Save research only"}</button>
                        <button disabled={saving === candidate.id} onClick={() => save(candidate, true)} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-50">Verify listing & queue drafts</button>
                        <button onClick={() => setEditing(null)} className="px-3 py-2 text-sm font-semibold text-stone-500">Cancel</button>
                      </div>
                    </div>
                  )}
                </article>
              ))}
            </div>}
        </section>
        <p className="text-xs text-stone-500"><Link to="/admin/agent" className="font-semibold text-orange-600">Back to Market Hunter research</Link></p>
      </div>
    </main>
  );
}
