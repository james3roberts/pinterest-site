import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { amazonProductAsin, canonicalAmazonProductUrl } from "../../lib/productEvidence";
import { summarizePinterestPinAnalytics } from "../../lib/pinAnalytics";

const CANDIDATE_FIELDS = [
  "id", "opportunity_id", "research_item_id", "product_title", "brand", "marketplace",
  "amazon_search_url", "amazon_url", "asin", "price", "currency", "rating",
  "review_count", "bought_last_month", "amazon_choice", "regular_price", "deal_price",
  "deal_label", "listing_evidence_url", "listing_verified_at", "affiliate_status",
  "status", "research_notes", "created_at",
].join(",");

function initialForm(candidate) {
  return {
    product_title: candidate.product_title || "",
    brand: candidate.brand || "",
    amazon_url: candidate.amazon_url || "",
    regular_price: candidate.regular_price ?? "",
    deal_price: candidate.deal_price ?? "",
    rating: candidate.rating ?? "",
    review_count: candidate.review_count ?? "",
    bought_last_month: candidate.bought_last_month || "",
    amazon_choice: Boolean(candidate.amazon_choice),
  };
}

function optionalNumber(value) {
  if (value === "" || value === null || value === undefined) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
}

export default function ProductScout() {
  const [candidates, setCandidates] = useState([]);
  const [pinStats, setPinStats] = useState({});
  const [forms, setForms] = useState({});
  const [confirmed, setConfirmed] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const { data, error: loadError } = await supabase
      .from("agent_product_candidates")
      .select(CANDIDATE_FIELDS)
      .order("created_at", { ascending: false })
      .limit(50);
    if (loadError) setError(loadError.message);
    else {
      const nextCandidates = data || [];
      setCandidates(nextCandidates);
      setForms((current) => {
        const next = { ...current };
        for (const candidate of nextCandidates) {
          if (!next[candidate.id]) next[candidate.id] = initialForm(candidate);
        }
        return next;
      });

      const candidateIds = nextCandidates.map((candidate) => candidate.id);
      if (candidateIds.length) {
        const { data: pinRows, error: pinError } = await supabase
          .from("pinterest_pins")
          .select("id,product_candidate_id,pinterest_pin_id")
          .in("product_candidate_id", candidateIds)
          .not("pinterest_pin_id", "is", null)
          .limit(500);
        if (pinError) setError(pinError.message);
        else {
          const pinToCandidate = Object.fromEntries((pinRows || []).map((pin) => [pin.id, pin.product_candidate_id]));
          const pinIds = (pinRows || []).map((pin) => pin.id);
          if (pinIds.length) {
            const { data: metricRows, error: metricError } = await supabase
              .from("pinterest_pin_analytics")
              .select("pin_id,period_start,period_end,metrics,fetched_at")
              .in("pin_id", pinIds)
              .order("fetched_at", { ascending: false })
              .limit(1000);
            if (metricError) setError(metricError.message);
            else {
              const grouped = {};
              for (const row of metricRows || []) {
                const candidateId = pinToCandidate[row.pin_id];
                if (!candidateId) continue;
                if (!grouped[candidateId]) grouped[candidateId] = [];
                grouped[candidateId].push(row);
              }
              setPinStats(Object.fromEntries(candidateIds.map((id) => [id, summarizePinterestPinAnalytics(grouped[id] || [])])));
            }
          } else setPinStats({});
        }
      } else setPinStats({});
    }
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  function change(candidate, field, value) {
    setForms((current) => ({
      ...current,
      [candidate.id]: { ...(current[candidate.id] || initialForm(candidate)), [field]: value },
    }));
  }

  async function queueDrafts(candidateId) {
    const { data: pending, error: lookupError } = await supabase
      .from("agent_tasks")
      .select("id")
      .eq("task_type", "product_candidate_verified")
      .in("status", ["pending", "in_progress"])
      .contains("input", { candidate_id: candidateId })
      .limit(1);
    if (lookupError) {
      setError("The listing is saved, but the draft task could not be checked: " + lookupError.message);
      return false;
    }
    if (pending?.length) {
      setNotice("Product listing is verified. Pin drafts are already queued.");
      return true;
    }
    const { error: taskError } = await supabase.from("agent_tasks").insert({
      task_type: "product_candidate_verified",
      status: "pending",
      input: { candidate_id: candidateId, requested_from: "product_listing_review" },
    });
    if (taskError) {
      setError("The listing is verified, but the Pin-draft task could not be queued: " + taskError.message);
      return false;
    }
    setNotice("Verified listing saved. Commercial Pin drafts are queued; they will use the ordinary product URL, not an affiliate link.");
    return true;
  }

  async function verify(candidate) {
    const form = forms[candidate.id] || initialForm(candidate);
    const asin = amazonProductAsin(form.amazon_url);
    if (!confirmed[candidate.id]) {
      setError("Confirm that you opened the exact product page and checked that it matches the research topic.");
      return;
    }
    if (!asin) {
      setError("Paste a direct Amazon product-page URL containing its 10-character ASIN. Search-result URLs are not accepted.");
      return;
    }
    if (!form.product_title.trim()) {
      setError("Enter the actual product name shown on the listing.");
      return;
    }

    setBusy(candidate.id);
    setError("");
    setNotice("");
    const canonicalUrl = canonicalAmazonProductUrl(form.amazon_url);
    const regularPrice = optionalNumber(form.regular_price);
    const dealPrice = optionalNumber(form.deal_price);
    const rating = optionalNumber(form.rating);
    const reviewCount = optionalNumber(form.review_count);
    if (rating !== null && rating > 5) {
      setError("Rating must be between 0 and 5.");
      return;
    }
    if (reviewCount !== null && !Number.isInteger(reviewCount)) {
      setError("Review count must be a whole number.");
      return;
    }
    const { error: saveError } = await supabase
      .from("agent_product_candidates")
      .update({
        product_title: form.product_title.trim(),
        brand: form.brand.trim() || null,
        amazon_url: canonicalUrl,
        asin,
        listing_evidence_url: canonicalUrl,
        listing_verified_at: new Date().toISOString(),
        regular_price: regularPrice,
        deal_price: dealPrice,
        price: dealPrice ?? regularPrice,
        rating,
        review_count: reviewCount,
        bought_last_month: form.bought_last_month.trim() || null,
        amazon_choice: Boolean(form.amazon_choice),
        affiliate_status: "not_approved",
        status: "verified",
      })
      .eq("id", candidate.id);
    if (saveError) {
      setError("Could not save listing verification: " + saveError.message);
      setBusy("");
      return;
    }
    setConfirmed((current) => ({ ...current, [candidate.id]: false }));
    await load();
    await queueDrafts(candidate.id);
    setBusy("");
  }

  async function dismiss(candidate) {
    setBusy(candidate.id);
    setError("");
    const { error: updateError } = await supabase
      .from("agent_product_candidates")
      .update({ status: "rejected" })
      .eq("id", candidate.id);
    if (updateError) setError(updateError.message);
    else {
      setNotice("Candidate dismissed.");
      await load();
    }
    setBusy("");
  }

  async function retryQueue(candidate) {
    setBusy(candidate.id);
    setError("");
    await queueDrafts(candidate.id);
    setBusy("");
  }

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-4">
          <div>
            <Link to="/admin/agent" className="text-sm font-semibold text-orange-600">JRC MARKET HUNTER</Link>
            <h1 className="mt-1 text-2xl font-bold text-stone-900">Product listing review</h1>
            <p className="mt-1 text-sm text-stone-500">Turn promising research topics into verified product destinations.</p>
          </div>
          <Link to="/admin/pins" className="rounded-lg bg-orange-600 px-3 py-2 text-sm font-semibold text-white">Pin review</Link>
        </div>
      </header>

      <div className="mx-auto max-w-5xl space-y-4 px-4 py-6">
        <section className="rounded-xl border border-orange-200 bg-white p-4">
          <h2 className="font-bold text-stone-900">How this step works</h2>
          <p className="mt-1 text-sm text-stone-600">Market Hunter finds the topic and opens the matching Amazon search. A listing becomes verified only after someone checks the exact product page. Saving it queues commercial Pin drafts with a normal Amazon product URL.</p>
          <p className="mt-2 text-xs text-stone-500">No affiliate tracking is added. Affiliate status remains “not approved” until Amazon accepts JRC. Do not paste an affiliate-tagged URL here.</p>
          <Link to="/admin/agent" className="mt-3 inline-block text-sm font-semibold text-orange-700 hover:underline">Back to market opportunities</Link>
        </section>

        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}

        {loading ? <p className="rounded-xl bg-white p-6 text-sm text-stone-500">Loading product candidates...</p>
          : candidates.length === 0 ? <section className="rounded-xl bg-white p-8 text-center"><h2 className="font-semibold text-stone-800">No product candidates yet</h2><p className="mt-1 text-sm text-stone-500">Run Pinterest market discovery. Qualified product-intent topics will appear here when the worker finishes.</p></section>
          : <div className="space-y-4">{candidates.map((candidate) => {
            const form = forms[candidate.id] || initialForm(candidate);
            const parsedAsin = amazonProductAsin(form.amazon_url);
            const isVerified = candidate.status === "verified" || candidate.status === "pin_drafts_created";
            return <article key={candidate.id} className="rounded-xl border border-stone-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className={`rounded-full px-2 py-1 text-xs font-semibold ${candidate.status === "pin_drafts_created" ? "bg-emerald-100 text-emerald-800" : isVerified ? "bg-sky-100 text-sky-800" : "bg-amber-100 text-amber-800"}`}>{candidate.status === "pin_drafts_created" ? "Pin drafts created" : isVerified ? "Listing verified" : candidate.status === "rejected" ? "Dismissed" : "Needs listing review"}</span>
                <span className="text-xs text-stone-400">{new Date(candidate.created_at).toLocaleDateString()}</span>
              </div>
              <h2 className="mt-2 text-lg font-bold text-stone-900">{candidate.product_title}</h2>
              {candidate.research_notes && <p className="mt-1 text-sm text-stone-600">{candidate.research_notes}</p>}
              {(() => {
                const stats = pinStats[candidate.id] || { pinCount: 0, outboundClicks: 0, impressions: 0, saves: 0 };
                return <div className="mt-3 rounded-lg bg-stone-50 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Pinterest performance</p>
                  {stats.pinCount > 0
                    ? <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-stone-700">
                        <span><strong>{stats.outboundClicks.toLocaleString()}</strong> outbound clicks</span>
                        <span>{stats.impressions.toLocaleString()} impressions</span>
                        <span>{stats.saves.toLocaleString()} saves</span>
                      </div>
                    : <p className="mt-1 text-sm text-stone-500">No Pin click data yet. After a linked Pin is published, use “Sync outbound-click results” in Market Hunter.</p>}
                  <p className="mt-1 text-xs text-stone-400">Outbound clicks are clicks from Pinterest to the destination. Counts use the latest available 90-day snapshot per Pin.</p>
                </div>;
              })()}
              {candidate.amazon_search_url && <a href={candidate.amazon_search_url} target="_blank" rel="noreferrer" className="mt-3 inline-flex rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold text-orange-700 hover:bg-stone-50">Open Amazon search results ↗</a>}

              {candidate.status === "rejected" ? null : candidate.status === "pin_drafts_created" ? (
                <p className="mt-4 text-sm text-emerald-700">Commercial drafts have been generated. Review them in Pin Review before approving or publishing.</p>
              ) : isVerified ? (
                <div className="mt-4 rounded-lg bg-stone-50 p-3">
                  <p className="text-sm font-semibold text-stone-800">Verified destination</p>
                  <a href={candidate.amazon_url} target="_blank" rel="noreferrer" className="mt-1 block break-all text-sm text-orange-700 underline">{candidate.amazon_url}</a>
                  <p className="mt-2 text-xs text-stone-500">ASIN {candidate.asin} · affiliate status: not approved</p>
                  <button onClick={() => retryQueue(candidate)} disabled={busy === candidate.id} className="mt-3 rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy === candidate.id ? "Queueing..." : "Queue commercial Pin drafts"}</button>
                </div>
              ) : (
                <div className="mt-4 space-y-3 border-t border-stone-100 pt-4">
                  <div><label className="mb-1 block text-xs font-semibold text-stone-600">Actual product name</label><input value={form.product_title} onChange={(event) => change(candidate, "product_title", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Brand (optional)</label><input value={form.brand} onChange={(event) => change(candidate, "brand", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Direct Amazon product URL</label><input value={form.amazon_url} onChange={(event) => change(candidate, "amazon_url", event.target.value)} placeholder="https://www.amazon.com/dp/..." className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /><p className="mt-1 text-xs text-stone-500">{parsedAsin ? `ASIN detected: ${parsedAsin}` : "Paste a product page, not search results."}</p></div>
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Regular price ($)</label><input type="number" min="0" step="0.01" value={form.regular_price} onChange={(event) => change(candidate, "regular_price", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Deal price ($)</label><input type="number" min="0" step="0.01" value={form.deal_price} onChange={(event) => change(candidate, "deal_price", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Rating</label><input type="number" min="0" max="5" step="0.1" value={form.rating} onChange={(event) => change(candidate, "rating", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Review count</label><input type="number" min="0" step="1" value={form.review_count} onChange={(event) => change(candidate, "review_count", event.target.value)} className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div><label className="mb-1 block text-xs font-semibold text-stone-600">Bought last month (optional)</label><input value={form.bought_last_month} onChange={(event) => change(candidate, "bought_last_month", event.target.value)} placeholder="e.g. 3K+ bought" className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm" /></div>
                    <label className="flex items-center gap-2 self-end rounded-lg border border-stone-200 p-3 text-sm text-stone-700"><input type="checkbox" checked={form.amazon_choice} onChange={(event) => change(candidate, "amazon_choice", event.target.checked)} /> Amazon's Choice shown on listing</label>
                  </div>
                  <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-stone-700"><input type="checkbox" checked={Boolean(confirmed[candidate.id])} onChange={(event) => setConfirmed((current) => ({ ...current, [candidate.id]: event.target.checked }))} className="mt-1" /><span>I opened the exact product page and confirmed it is live and matches this research topic. I am not claiming Amazon affiliate approval.</span></label>
                  <div className="flex flex-wrap gap-2">
                    <button onClick={() => verify(candidate)} disabled={busy === candidate.id} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy === candidate.id ? "Saving..." : "Verify listing & create Pin drafts"}</button>
                    <button onClick={() => dismiss(candidate)} disabled={busy === candidate.id} className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-600 disabled:opacity-50">Dismiss</button>
                  </div>
                </div>
              )}
            </article>;
          })}</div>}
      </div>
    </main>
  );
}
