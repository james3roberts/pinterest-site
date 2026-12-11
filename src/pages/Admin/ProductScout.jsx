import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { rankOpportunities } from "../../lib/opportunityRanking";
import { amazonProductAsin, amazonEvidenceMatchesCandidate, safeAffiliateStatus, buildVerifiedProductPinDrafts } from "../../lib/productEvidence";

const angles = [
  { name: "Problem / solution", title: (p) => `A smarter way to handle ${p}`, description: (p) => `Looking for a better ${p}? See what to check before choosing one, including practical features, fit, and value.` },
  { name: "Buying checklist", title: (p) => `What to look for before buying ${p}`, description: (p) => `Use this quick buying checklist for ${p}: compare useful features, quality, comfort, and the details that matter most.` },
  { name: "Use case", title: (p) => `Is ${p} right for your everyday routine?`, description: (p) => `Explore where ${p} may fit into everyday use and which product details are worth checking first.` },
  { name: "Comparison angle", title: (p) => `How to compare ${p} options`, description: (p) => `Not all ${p} are alike. Compare specifications, customer feedback, included features, and total value before deciding.` },
  { name: "Gift / discovery", title: (p) => `Considering ${p}? Start with these details`, description: (p) => `A practical product idea to research. Check current availability, verified customer feedback, and delivery details before purchasing.` },
];


function evidenceSourceLabels(evidence) {
  return [...new Set((Array.isArray(evidence) ? evidence : []).map((entry) => String(entry?.source || "").trim()).filter(Boolean))];
}

export default function ProductScout() {
  const [opportunities, setOpportunities] = useState([]);
  const [researchSignals, setResearchSignals] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [discoveries, setDiscoveries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [forms, setForms] = useState({});

  const load = useCallback(async () => {
    setLoading(true);
    const [opp, signals, cand, found] = await Promise.all([
      supabase.from("agent_opportunities").select("id,niche,opportunity_title,score,status,score_explanation,evidence").in("status", ["discovered", "approved"]).order("score", { ascending: false }).limit(30),
      supabase.from("agent_research_items").select("id,headline,summary,source_name,observed_at,metadata").eq("source_name", "Pinterest Trends (manual import)").order("observed_at", { ascending: false }).limit(30),
      supabase.from("agent_product_candidates").select("*").order("created_at", { ascending: false }).limit(50),
      supabase.from("agent_product_discoveries").select("*").order("discovery_score", { ascending: false }).order("discovered_at", { ascending: false }).limit(100),
    ]);
    if (opp.error) setError(opp.error.message); else setOpportunities(opp.data || []);
    if (signals.error) setError(signals.error.message); else setResearchSignals(signals.data || []);
    if (cand.error) setError(cand.error.message); else setCandidates(cand.data || []);
    if (found.error) setError(found.error.message); else setDiscoveries(found.data || []);
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  const rankedOpportunities = rankOpportunities(opportunities);

  async function createLead(opportunity) {
    setBusy(opportunity.id); setError(""); setNotice("");
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "product_scout",
      status: "pending",
      input: { opportunity_id: opportunity.id, requested_from: "product_scout_dashboard" },
    });
    if (insertError) setError(insertError.message);
    else setNotice("Product discovery queued. The worker will search an authorized product-data source and save individual listings when it picks up the task.");
    setBusy("");
  }

  async function createSignalLead(signal) {
    setBusy(signal.id); setError(""); setNotice("");
    const { error: insertError } = await supabase.from("agent_tasks").insert({
      task_type: "product_scout",
      status: "pending",
      input: { research_item_id: signal.id, requested_from: "product_scout_dashboard" },
    });
    if (insertError) setError(insertError.message);
    else setNotice("Exploratory product discovery queued. The worker will search for individual listings; this does not qualify the trend as a sales opportunity.");
    setBusy("");
  }

  function change(id, field, value) {
    setForms((current) => ({ ...current, [id]: { ...(current[id] || {}), [field]: value } }));
  }

  async function saveObservedSignals(candidate) {
    const form = forms[candidate.id] || {};
    const boughtText = (form.bought_last_month ?? candidate.bought_last_month ?? "").trim();
    const regularPriceText = form.regular_price ?? candidate.regular_price ?? "";
    const dealPriceText = form.deal_price ?? candidate.deal_price ?? "";
    const evidenceUrl = (form.signal_evidence_url ?? candidate.signal_evidence_url ?? "").trim();
    const regularPrice = regularPriceText === "" ? null : Number(regularPriceText);
    const dealPrice = dealPriceText === "" ? null : Number(dealPriceText);
    const amazonChoice = form.amazon_choice ?? candidate.amazon_choice ?? false;
    if (!boughtText && !amazonChoice && regularPriceText === "" && dealPriceText === "" && !evidenceUrl) {
      setError("Enter at least one observed shopping signal before saving.");
      return;
    }
    if ((regularPrice !== null && (!Number.isFinite(regularPrice) || regularPrice < 0)) ||
        (dealPrice !== null && (!Number.isFinite(dealPrice) || dealPrice < 0)) ||
        (evidenceUrl && !amazonEvidenceMatchesCandidate(evidenceUrl, candidate.asin))) {
      setError("Prices must be valid non-negative amounts, and an evidence URL must point to this candidate's exact Amazon product listing.");
      return;
    }
    setBusy(candidate.id); setError(""); setNotice("");
    const { error: updateError } = await supabase.from("agent_product_candidates").update({
      bought_last_month: boughtText || null,
      amazon_choice: form.amazon_choice ?? candidate.amazon_choice ?? false,
      regular_price: regularPrice,
      deal_price: dealPrice,
      deal_label: (form.deal_label ?? candidate.deal_label ?? "").trim() || null,
      signal_evidence_url: evidenceUrl || null,
      signals_observed_at: new Date().toISOString(),
      signal_evidence_note: "Manually observed by JRC on the Amazon listing; not independently verified by the agent.",
    }).eq("id", candidate.id);
    if (updateError) setError(updateError.message);
    else { setNotice("Observed Amazon shopping signals saved separately. Listing verification status was not changed."); await load(); }
    setBusy("");
  }

  async function saveListingObservations(candidate) {
    const form = forms[candidate.id] || {};
    const ratingText = form.rating ?? candidate.rating ?? "";
    const reviewsText = form.review_count ?? candidate.review_count ?? "";
    const priceText = form.price ?? candidate.price ?? "";
    const amazonUrl = (form.amazon_url ?? candidate.amazon_url ?? "").trim();
    const rating = Number(ratingText);
    const reviews = Number(reviewsText);
    const price = Number(priceText);
    const listingAsin = amazonProductAsin(amazonUrl);
    if (!listingAsin || (candidate.asin && listingAsin !== String(candidate.asin).toUpperCase()) ||
        priceText === "" || ratingText === "" || reviewsText === "" ||
        !Number.isFinite(price) || price < 0 ||
        !Number.isFinite(rating) || rating < 0 || rating > 5 ||
        !Number.isInteger(reviews) || reviews < 0) {
      setError("Enter the exact Amazon product URL (with its ASIN), current price, star rating, and review count before saving listing observations. The ASIN must match the candidate when one is recorded.");
      return;
    }
    setBusy(candidate.id); setError(""); setNotice("");
    const { error: updateError } = await supabase.from("agent_product_candidates").update({
      amazon_url: amazonUrl,
      asin: listingAsin,
      price,
      rating,
      review_count: reviews,
      delivery_estimate: (form.delivery_estimate ?? candidate.delivery_estimate ?? "").trim() || null,
      listing_evidence_url: amazonUrl,
      listing_verified_at: null,
      status: "needs_listing_review",
      affiliate_status: safeAffiliateStatus(form.affiliate_status ?? candidate.affiliate_status),
    }).eq("id", candidate.id);
    if (updateError) setError("Could not save listing observations: " + updateError.message);
    else {
      setNotice("Listing observations saved. The candidate remains unverified until the exact listing and delivery details are checked.");
      await load();
    }
    setBusy("");
  }

  async function saveVerification(candidate) {
    const form = forms[candidate.id] || {};
    const ratingText = form.rating ?? candidate.rating ?? "";
    const reviewsText = form.review_count ?? candidate.review_count ?? "";
    const rating = Number(ratingText);
    const reviews = Number(reviewsText);
    const amazonUrl = (form.amazon_url ?? candidate.amazon_url ?? "").trim();
    const delivery = (form.delivery_estimate ?? candidate.delivery_estimate ?? "").trim();
    const productImage = (form.product_image_url ?? candidate.product_image_url ?? "").trim();
    const imageSource = (form.product_image_source ?? candidate.product_image_source ?? "").trim();
    const priceText = form.price ?? candidate.price ?? "";
    const price = priceText === "" ? null : Number(priceText);
    const listingAsin = amazonProductAsin(amazonUrl);
    const validAmazonUrl = Boolean(listingAsin) &&
      (!candidate.asin || listingAsin === String(candidate.asin).toUpperCase());
    const imageProvided = Boolean(productImage || imageSource);
    let validImageUrl = true;
    if (productImage) {
      try { validImageUrl = new URL(productImage).protocol === "https:"; }
      catch { validImageUrl = false; }
    }
    if (!validAmazonUrl || !delivery || ratingText === "" || reviewsText === "" ||
        !Number.isFinite(rating) || rating < 0 || rating > 5 ||
        !Number.isInteger(reviews) || reviews < 0 ||
        (price !== null && (!Number.isFinite(price) || price < 0)) ||
        (imageProvided && (!productImage || !imageSource || !validImageUrl))) {
      setError("Enter the exact HTTPS Amazon product URL (with its ASIN), rating, review count, and delivery estimate. The ASIN must match the candidate when one is recorded. Price is optional; if you add a product image, include its HTTPS URL and permission/source details.");
      return;
    }
    setBusy(candidate.id); setError(""); setNotice("");
    const { error: updateError } = await supabase.from("agent_product_candidates").update({
      amazon_url: amazonUrl,
      asin: listingAsin,
      product_image_url: productImage || null,
      product_image_source: imageSource || null,
      price,
      rating,
      review_count: reviews,
      delivery_estimate: delivery,
      listing_evidence_url: amazonUrl,
      listing_verified_at: new Date().toISOString(),
      affiliate_status: safeAffiliateStatus(form.affiliate_status ?? candidate.affiliate_status),
      status: "verified",
    }).eq("id", candidate.id);
    if (updateError) setError(updateError.message);
    else { setNotice("Listing details saved as manually verified. Recheck price and delivery before publishing."); await load(); }
    setBusy("");
  }

  async function createPinDrafts(candidate) {
    if (candidate.status !== "verified") {
      setError("Verify the live listing details before creating Pin drafts.");
      return;
    }
    setBusy(candidate.id); setError(""); setNotice("");
    const existing = await supabase.from("pinterest_pins").select("id").eq("product_candidate_id", candidate.id).eq("agent_generated", true).limit(1);
    if (existing.error) {
      setError("Could not check existing Pin drafts: " + existing.error.message);
      setBusy("");
      return;
    }
    if (existing.data?.length) {
      setNotice("This candidate already has agent-generated Pin drafts. Open Pin Review to work with the existing batch instead of creating duplicates.");
      setBusy("");
      return;
    }
    const rows = buildVerifiedProductPinDrafts(candidate, angles, 2);
    if (!rows.length) {
      setError("This candidate's verified status, ASIN, product URL, and verification timestamp do not agree. Recheck the listing before creating commercial Pins.");
      setBusy("");
      return;
    }
    rows.forEach((row) => { row.opportunity_id = candidate.opportunity_id; });
    const { error: insertError } = await supabase.from("pinterest_pins").insert(rows);
    if (insertError) setError(insertError.message);
    else {
      await supabase.from("agent_product_candidates").update({ status: "pin_drafts_created" }).eq("id", candidate.id);
      const { error: renderError } = await supabase.from("agent_tasks").insert({
        task_type: "pin_render", status: "pending", input: { candidate_id: candidate.id },
      });
      setNotice(renderError
        ? "Created two Pin text drafts, but image rendering could not be queued: " + renderError.message
        : "Created two distinct Pin drafts and queued their branded graphics. They remain drafts; nothing is published.");
      await load();
    }
    setBusy("");
  }

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5">
          <div><Link to="/admin" className="text-sm font-semibold text-orange-600">JRC GEAR GUIDE / ADMIN</Link><h1 className="mt-1 text-2xl font-bold text-stone-900">Product Scout</h1><p className="mt-1 text-sm text-stone-500">Product leads, listing checks, and two-Pin starter batches</p></div>
          <div className="flex gap-2"><Link to="/admin/pins" className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white">Pin Review</Link><Link to="/admin/agent" className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Market Hunter</Link></div>
        </div>
      </header>
      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="rounded-xl border border-amber-200 bg-white p-5">
          <h2 className="font-bold text-stone-900">Product discovery and listing verification</h2>
          <p className="mt-1 text-sm text-stone-600">The worker can discover individual listings through the authorized eBay Browse API when its credentials are configured. Provider results are research candidates only: they do not verify an Amazon listing, establish affiliate eligibility, or authorize a Pin destination. The agent does not scrape Amazon or invent product facts. Retailer images are not copied.</p>
        </section>
        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="border-b border-stone-100 p-5"><h2 className="font-bold">Promising opportunities</h2><p className="text-sm text-stone-500">Turn a market signal into actual product listings using the configured discovery provider.</p></div>
          {loading ? <p className="p-5 text-sm text-stone-500">Loading…</p> : opportunities.length === 0 ? <p className="p-5 text-sm text-stone-500">No opportunities yet. Run a market scan first.</p> : <div className="divide-y divide-stone-100">{rankedOpportunities.map((opp, index) => <div key={opp.id} className="flex flex-col justify-between gap-3 p-5 sm:flex-row sm:items-center"><div><p className="font-semibold text-stone-900">{opp.opportunity_title}</p><p className="text-xs font-semibold text-orange-700">Priority #{index + 1} · {opp.priority.score}/100</p><p className="text-xs text-stone-500">{opp.priority.rationale}</p><p className="text-xs text-stone-500">{opp.niche} · signal score {Number(opp.score).toFixed(0)} · {opp.status}</p>
<p className="mt-1 text-xs text-stone-500">Buyer intent {opp.score_explanation?.buyer_intent_score ?? "—"}/100 · Product fit {opp.score_explanation?.product_fit_score ?? "—"}/100 · Evidence {opp.score_explanation?.evidence_quality_score ?? "—"}/100 · Affiliate route: unverified</p>
<p className="text-xs text-stone-500">Evidence freshness: {opp.score_explanation?.evidence_freshness_score ?? "—"}/20 · Latest observation: {opp.score_explanation?.latest_observation_age_days == null ? "unknown" : Math.round(opp.score_explanation.latest_observation_age_days) + " days ago"}</p>
<p className="text-xs text-stone-400">Recorded sources: {evidenceSourceLabels(opp.evidence).length || 0}{evidenceSourceLabels(opp.evidence).length ? " · " + evidenceSourceLabels(opp.evidence).join(", ") : ""}</p>
<p className="text-xs text-stone-400">{opp.score_explanation?.qualification_reason || "Research signal only; product and affiliate checks are still required."}</p>
</div><button onClick={() => createLead(opp)} disabled={!!busy} className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{busy === opp.id ? "Creating…" : "Run product discovery"}</button></div>)}</div>}
        </section>
        <section className="rounded-xl border border-stone-200 bg-white">
          <div className="border-b border-stone-100 p-5"><h2 className="font-bold text-stone-900">Pinterest trends to investigate</h2><p className="text-sm text-stone-500">These imported signals are not qualified opportunities. Queue one to create a linked product-search lead and manually investigate whether real products and monetization paths exist.</p></div>
          {researchSignals.length === 0 ? <p className="p-5 text-sm text-stone-500">No manually imported Pinterest trend signals found. Import trends from Market Hunter first.</p> : <div className="divide-y divide-stone-100">{researchSignals.map((signal) => {
            const audience = [signal.metadata?.age_group, signal.metadata?.gender].filter(Boolean).join(" · ");
            return <div key={signal.id} className="flex flex-col justify-between gap-3 p-5 sm:flex-row sm:items-center">
              <div className="min-w-0"><p className="font-semibold text-stone-900">{signal.headline}</p><p className="mt-1 text-xs text-stone-500">{signal.metadata?.category || "Unspecified category"}{signal.metadata?.growth ? " · " + signal.metadata.growth : ""}{signal.metadata?.metric_label ? " · Ranked by " + signal.metadata.metric_label : ""}{audience ? " · " + audience : ""}</p>{signal.summary && <p className="mt-1 text-xs text-stone-500">{signal.summary}</p>}</div>
              <button onClick={() => createSignalLead(signal)} disabled={!!busy} className="shrink-0 rounded-lg border border-orange-300 px-4 py-2 text-sm font-bold text-orange-700 disabled:opacity-50">{busy === signal.id ? "Queueing…" : "Discover actual products"}</button>
            </div>;
          })}</div>}
        </section>
        <section className="space-y-3">
          <div><h2 className="text-xl font-bold text-stone-900">Discovered products</h2><p className="text-sm text-stone-500">Individual listings returned by the authorized provider, ranked by listing quality signals. These are not verified Amazon products or affiliate-ready destinations.</p></div>
          {discoveries.length === 0 ? <div className="rounded-xl border border-stone-200 bg-white p-5 text-sm text-stone-500">No individual products discovered yet. Queue an opportunity above. If the worker reports that the provider is not configured, add the eBay application keys to the private Ubuntu agent/.env file and rerun the task.</div> : <div className="divide-y divide-stone-100 rounded-xl border border-stone-200 bg-white">{discoveries.map((item) => <article key={item.id} className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center"><div className="min-w-0"><p className="font-semibold text-stone-900">{item.product_title}</p><p className="text-xs text-stone-500">{item.provider === "ebay_browse" ? "eBay Browse API" : item.provider} · {item.condition || "Condition not supplied"} · discovery score {Number(item.discovery_score || 0).toFixed(0)}/100</p><p className="text-xs text-stone-500">{item.price != null ? (item.currency || "USD") + " " + Number(item.price).toFixed(2) : "Price not supplied"}{item.seller_username ? " · Seller: " + item.seller_username : ""}{item.seller_feedback_percentage != null ? " · " + item.seller_feedback_percentage + "% feedback" : ""}</p><p className="text-xs text-stone-400">Listing discovery only · {new Date(item.discovered_at).toLocaleString()}</p></div><a href={item.item_url} target="_blank" rel="noreferrer" className="h-fit shrink-0 rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Inspect source listing ↗</a></article>)}</div>}
        </section>
        <section className="space-y-4">
          <div><h2 className="text-xl font-bold text-stone-900">Product candidates</h2><p className="text-sm text-stone-500">Check the exact listing before creating product-related drafts. Listing verification and affiliate approval are separate; this screen does not create affiliate tracking links.</p></div>
          {candidates.length === 0 ? <div className="rounded-xl border border-stone-200 bg-white p-6 text-sm text-stone-500">No product candidates yet.</div> : candidates.map((candidate) => {
            const form = forms[candidate.id] || {};
            const field = (name, value) => form[name] ?? value ?? "";
            return <article key={candidate.id} className="rounded-xl border border-stone-200 bg-white p-5">
              <div className="flex flex-col justify-between gap-3 sm:flex-row"><div><span className="rounded-full bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600">{candidate.status.replaceAll("_", " ")}</span><h3 className="mt-2 font-bold text-stone-900">{candidate.product_title}</h3><p className="text-xs text-stone-500">Amazon {candidate.marketplace} · {candidate.asin || "ASIN not recorded"}</p></div><a href={candidate.amazon_search_url} target="_blank" rel="noreferrer" className="h-fit rounded-lg border border-orange-200 px-4 py-2 text-sm font-semibold text-orange-700">Open Amazon search ↗</a></div>
              <section className="mt-4 rounded-lg border border-stone-200 bg-stone-50 p-4">
                <h4 className="font-semibold text-stone-800">Discovery provenance</h4>
                <p className="mt-1 text-xs text-stone-600">Why this candidate was created. A trend or research source is a discovery lead, not proof of product quality or listing details.</p>
                {candidate.research_item_id && <p className="mt-2 text-xs text-stone-500">Linked research record: <span className="font-mono">{candidate.research_item_id}</span></p>}
                <p className="mt-2 whitespace-pre-wrap break-words text-xs leading-5 text-stone-700">{candidate.research_notes || "No discovery notes were recorded for this candidate."}</p>
              </section>
              <section className="mt-5 rounded-lg border border-blue-200 bg-blue-50/40 p-4">
                <h4 className="font-semibold text-stone-800">Observed Amazon shopping signals</h4>
                <p className="mt-1 text-xs text-stone-600">Record what you see on the live listing. These are research observations, not verified listing fields, and saving them will not unlock Pin generation.</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <label className="text-xs font-semibold text-stone-600">Bought in the last month (listing text)<input value={field("bought_last_month", candidate.bought_last_month)} onChange={(e) => change(candidate.id, "bought_last_month", e.target.value)} placeholder="e.g. 3K+ bought in past month" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-2 text-sm font-normal"/></label>
                  <label className="flex items-center gap-2 text-xs font-semibold text-stone-600"><input type="checkbox" checked={Boolean(field("amazon_choice", candidate.amazon_choice))} onChange={(e) => change(candidate.id, "amazon_choice", e.target.checked)}/> Amazon's Choice badge observed</label>
                  <label className="text-xs font-semibold text-stone-600">Regular price (USD)<input type="number" min="0" step="0.01" value={field("regular_price", candidate.regular_price)} onChange={(e) => change(candidate.id, "regular_price", e.target.value)} placeholder="25.00" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-2 text-sm font-normal"/></label>
                  <label className="text-xs font-semibold text-stone-600">Deal price (USD)<input type="number" min="0" step="0.01" value={field("deal_price", candidate.deal_price)} onChange={(e) => change(candidate.id, "deal_price", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-2 text-sm font-normal"/></label>
                  <label className="text-xs font-semibold text-stone-600">Deal label<input value={field("deal_label", candidate.deal_label)} onChange={(e) => change(candidate.id, "deal_label", e.target.value)} placeholder="Limited-time deal" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-2 text-sm font-normal"/></label>
                  <label className="text-xs font-semibold text-stone-600">Evidence URL<input value={field("signal_evidence_url", candidate.signal_evidence_url)} onChange={(e) => change(candidate.id, "signal_evidence_url", e.target.value)} placeholder="Amazon listing URL" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-2 text-sm font-normal"/></label>
                </div>
                <button onClick={() => saveObservedSignals(candidate)} disabled={!!busy} className="mt-3 rounded-lg border border-blue-300 bg-white px-4 py-2 text-sm font-bold text-blue-800 disabled:opacity-50">{busy === candidate.id ? "Saving…" : "Save observed shopping signals"}</button>
                {candidate.signals_observed_at && <p className="mt-2 text-xs text-stone-500">Observed {new Date(candidate.signals_observed_at).toLocaleString()} · {candidate.signal_evidence_note || "Manual listing observation"}</p>}
              </section>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <label className="text-xs font-semibold text-stone-600">Exact Amazon product URL<input value={field("amazon_url", candidate.amazon_url)} onChange={(e) => change(candidate.id, "amazon_url", e.target.value)} placeholder="https://www.amazon.com/dp/…" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600 sm:col-span-2">Optional authorized product image URL<input value={field("product_image_url", candidate.product_image_url)} onChange={(e) => change(candidate.id, "product_image_url", e.target.value)} placeholder="Leave blank to use JRC's original illustration" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Image source / permission (only if adding an image)<input value={field("product_image_source", candidate.product_image_source)} onChange={(e) => change(candidate.id, "product_image_source", e.target.value)} placeholder="Manufacturer media / authorized API" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Current listing price (USD)<input type="number" min="0" step="0.01" value={field("price", candidate.price)} onChange={(e) => change(candidate.id, "price", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Rating (out of 5)<input type="number" min="0" max="5" step="0.1" value={field("rating", candidate.rating)} onChange={(e) => change(candidate.id, "rating", e.target.value)} placeholder="e.g. 4.6" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Review count<input type="number" min="0" step="1" value={field("review_count", candidate.review_count)} onChange={(e) => change(candidate.id, "review_count", e.target.value)} placeholder="e.g. 1240" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Delivery estimate<input value={field("delivery_estimate", candidate.delivery_estimate)} onChange={(e) => change(candidate.id, "delivery_estimate", e.target.value)} placeholder="Exact estimate shown for your address" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600">Affiliate status (approval must be documented separately)<select value={safeAffiliateStatus(field("affiliate_status", candidate.affiliate_status))} onChange={(e) => change(candidate.id, "affiliate_status", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"><option value="unknown">Unknown / not checked</option> <option value="ineligible">Ineligible</option><option value="not_approved">JRC not approved yet</option></select></label>
              </div>
              <div className="mt-4 flex flex-wrap gap-2"><button onClick={() => saveListingObservations(candidate)} disabled={!!busy} className="rounded-lg border border-blue-300 bg-white px-4 py-2 text-sm font-bold text-blue-800 disabled:opacity-50">{busy === candidate.id ? "Saving…" : "Save listing observations"}</button><button onClick={() => saveVerification(candidate)} disabled={!!busy} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-50">Mark listing details checked</button><button onClick={() => createPinDrafts(candidate)} disabled={!!busy || candidate.status !== "verified"} className="rounded-lg border border-orange-300 px-4 py-2 text-sm font-bold text-orange-700 disabled:opacity-40">Generate 2 Pin drafts</button></div>
              {candidate.listing_verified_at && ["verified", "pin_drafts_created"].includes(candidate.status) ? <p className="mt-3 text-xs text-stone-500">Listing details manually checked {new Date(candidate.listing_verified_at).toLocaleString()} · Rating {candidate.rating}/5 · {candidate.review_count} reviews · Delivery: {candidate.delivery_estimate} · Affiliate approval: {safeAffiliateStatus(candidate.affiliate_status)}. Commercial drafts use the checked product URL; affiliate eligibility remains separate.</p> : candidate.status === "pin_drafts_created" ? <p className="mt-3 text-xs text-amber-700">Pin drafts created, but the exact product listing has not been verified yet. Drafts are generic buying guidance and have no affiliate destination.</p> : null}
            </article>;
          })}
        </section>
      </div>
    </main>
  );
}
