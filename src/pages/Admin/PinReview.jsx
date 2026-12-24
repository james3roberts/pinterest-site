import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import { validatePinForApproval } from "../../lib/pinApproval";
import { isUsableDailyPinDraft } from "../../lib/pinQuality";
import { BOARD_NAMES, KNOWN_EXISTING_BOARDS, boardDescriptionForName, boardForTopic } from "../../lib/boardStrategy";
import { buildManualPinFields, buildManualPinPackage, canManuallyPublishPin, canRecordManualPublishPin, extractPinterestPinId, hasVerifiedOriginalArtworkProvenance, hasVerifiedPhotoProvenance, isInformationalPin, requiresDestinationConfirmation } from "../../lib/manualPin";
import { buildManualPinAnalyticsMetrics, latestPinterestPinAnalytics, readPinterestPinMetrics, summarizePinterestPinAnalytics } from "../../lib/pinAnalytics";

export default function PinReview() {
  const [pins, setPins] = useState([]);
  const [approvedImageAssetUrls, setApprovedImageAssetUrls] = useState(() => new Set());
  const [registeredBoards, setRegisteredBoards] = useState([]);
  const [forms, setForms] = useState({});
  const [destinationConfirmed, setDestinationConfirmed] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState([]);
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectCategory, setRejectCategory] = useState("Graphic or layout is not good enough");
  const [rejectNotes, setRejectNotes] = useState("");
  const [feedbackWindow, setFeedbackWindow] = useState(30);
  const [reconcilePinId, setReconcilePinId] = useState("");
  const [manualPinUrls, setManualPinUrls] = useState({});
  const [copyNotice, setCopyNotice] = useState("");
  const [manualPackageEdits, setManualPackageEdits] = useState({});
  const [topicSuggestion, setTopicSuggestion] = useState("");
  const [suggestionBusy, setSuggestionBusy] = useState(false);
  const [analyticsRows, setAnalyticsRows] = useState([]);
  const [analyticsError, setAnalyticsError] = useState("");
  const [analyticsSyncBusy, setAnalyticsSyncBusy] = useState(false);
  const [manualAnalyticsInputs, setManualAnalyticsInputs] = useState({});
  const [manualAnalyticsBusy, setManualAnalyticsBusy] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    const since = new Date(Date.now() - feedbackWindow * 24 * 60 * 60 * 1000).toISOString();
    const [historyResult, feedbackResult, analyticsResult] = await Promise.all([
      supabase.from("pinterest_pins")
        .select("id,title,description,image_url,destination_url,status,created_at,creative_angle,keywords,pin_type,board_name,opportunity_id,pinterest_board_id,pinterest_pin_id,publish_error,published_at,pinterest_url,publish_environment,publish_access_tier,manual_published_at,manual_upload_copied_at,manual_pinterest_url,planned_publish_date,daily_slot,daily_slot_position")
        .in("status", ["queued", "publishing", "publish_failed", "publish_unknown", "published", "manual_published"])
        .order("created_at", { ascending: false }).limit(100),
      supabase.from("agent_decision_feedback")
        .select("id,pin_id,opportunity_id,reason_category,reason_notes,opportunity_title_snapshot,niche_snapshot,created_at,reviewed_at")
        .not("pin_id", "is", null).gte("created_at", since).order("created_at", { ascending: false }).limit(50),
      supabase.from("pinterest_pin_analytics")
        .select("pin_id,pinterest_pin_id,period_start,period_end,metrics,fetched_at")
        .order("fetched_at", { ascending: false }).limit(1000),
    ]);

    if (historyResult.error || feedbackResult.error) {
      setError(historyResult.error?.message || feedbackResult.error?.message);
      setLoading(false);
      return;
    }

    // Fetch the review queue separately and page through it so publishing history
    // can never crowd older drafts out of the admin review screen.
    const reviewPins = [];
    for (let offset = 0; ; offset += 500) {
      const { data, error: reviewError } = await supabase.from("pinterest_pins")
        .select("id,title,description,image_url,destination_url,status,created_at,creative_angle,keywords,pin_type,board_name,opportunity_id,pinterest_board_id,pinterest_pin_id,publish_error,published_at,pinterest_url,publish_environment,publish_access_tier,manual_published_at,manual_upload_copied_at,manual_pinterest_url,planned_publish_date,daily_slot,daily_slot_position")
        .in("status", ["draft", "ready"])
        .order("created_at", { ascending: true })
        .range(offset, offset + 499);
      if (reviewError) {
        setError(reviewError.message);
        setLoading(false);
        return;
      }
      const page = data || [];
      reviewPins.push(...page);
      if (page.length < 500) break;
    }

    const nextPins = [...reviewPins, ...(historyResult.data || [])];
    const imageUrls = new Set(nextPins.map((pin) => String(pin.image_url || "").trim()).filter(Boolean));
    const verifiedPhotoUrls = new Set();
    const verifiedArtworkUrls = new Set();
    let photoProvenanceError = null;
    // Read the media library in bounded pages instead of building a large
    // PostgREST IN(...) query from every Pin image URL. Hundreds of long
    // Supabase Storage URLs can exceed browser/proxy request-line limits,
    // making a healthy media_assets table look unavailable and disabling review.
    for (let offset = 0; ; offset += 500) {
      const { data, error: mediaError } = await supabase.from("media_assets")
        .select("public_url,alt_text")
        .eq("bucket", "jrc-pins")
        .order("id", { ascending: true })
        .range(offset, offset + 499);
      if (mediaError) {
        photoProvenanceError = mediaError;
        break;
      }
      const page = data || [];
      for (const asset of page) {
        if (!asset.public_url || !imageUrls.has(String(asset.public_url).trim())) continue;
        if (hasVerifiedPhotoProvenance(asset.alt_text)) verifiedPhotoUrls.add(asset.public_url);
        if (hasVerifiedOriginalArtworkProvenance(asset.alt_text)) verifiedArtworkUrls.add(asset.public_url);
      }
      if (page.length < 500) break;
    }
    // Fail closed if provenance cannot be checked. An HTTPS URL alone does not
    // prove that a Pin uses a licensed photograph rather than legacy vector art.
    const approvedImageUrls = new Set([...verifiedPhotoUrls, ...verifiedArtworkUrls]);
    setApprovedImageAssetUrls(photoProvenanceError ? new Set() : approvedImageUrls);
    setPins(nextPins.map((pin) => ({
      ...pin,
      photo_verified: !photoProvenanceError && verifiedPhotoUrls.has(String(pin.image_url || "").trim()),
      artwork_verified: !photoProvenanceError && verifiedArtworkUrls.has(String(pin.image_url || "").trim()),
      image_verified: !photoProvenanceError && approvedImageUrls.has(String(pin.image_url || "").trim()),
    })));
    if (photoProvenanceError) {
      setError((current) => current || `Photo provenance lookup failed: ${photoProvenanceError.message || "unknown media library error"}. Pin approval and manual publishing remain disabled until the photo library can be checked.`);
    }
    setFeedback(feedbackResult.data || []);
    setAnalyticsRows(analyticsResult.error ? [] : (analyticsResult.data || []));
    setAnalyticsError(analyticsResult.error?.message || "");
    const { data: boardRows, error: boardError } = await supabase
      .from("agent_board_settings")
      .select("board_name")
      .eq("is_active", true)
      .order("board_name", { ascending: true });
    if (boardError) setError((current) => current || boardError.message);
    else setRegisteredBoards((boardRows || []).map((row) => row.board_name));
    setLoading(false);
  }, [feedbackWindow]);
  useEffect(() => {
    load();
    let refreshTimer;
    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => load(), 350);
    };
    const channel = supabase.channel("jrc-finds-admin-pin-review")
      .on("postgres_changes", {
        event: "*", schema: "public", table: "pinterest_pins",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_decision_feedback",
      }, scheduleRefresh)
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_board_settings",
      }, scheduleRefresh)
      .subscribe();
    return () => {
      window.clearTimeout(refreshTimer);
      supabase.removeChannel(channel);
    };
  }, [load]);

  const analyticsSummary = summarizePinterestPinAnalytics(analyticsRows);
  const analyticsPins = latestPinterestPinAnalytics(analyticsRows)
    .map((row) => ({
      ...row,
      pin: pins.find((pin) => pin.id === row.pin_id),
      metrics: readPinterestPinMetrics(row.metrics),
      source: row.metrics?.jrc_source === "manual" ? "Manual entry" : "Pinterest API",
    }))
    .sort((a, b) => b.metrics.outboundClicks - a.metrics.outboundClicks);

  async function queueAnalyticsSync() {
    setAnalyticsSyncBusy(true);
    setError("");
    const { error: taskError } = await supabase.from("agent_tasks").insert({
      task_type: "pin_analytics_sync",
      status: "pending",
      input: { requested_from: "pin_review_dashboard" },
    });
    if (taskError) setError("Could not queue Pinterest analytics refresh: " + taskError.message);
    else setNotice("Pinterest analytics refresh queued. New numbers will appear after the worker finishes.");
    setAnalyticsSyncBusy(false);
  }

  function manualAnalyticsValue(pin, field) {
    const current = manualAnalyticsInputs[pin.id] || {};
    if (current[field] !== undefined) return current[field];
    if (field === "period_start") return new Date(Date.now() - 89 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
    if (field === "period_end") return new Date().toISOString().slice(0, 10);
    return "0";
  }

  function changeManualAnalytics(pin, field, value) {
    setManualAnalyticsInputs((current) => ({
      ...current,
      [pin.id]: { ...(current[pin.id] || {}), [field]: value },
    }));
  }

  async function queueManualAnalytics(pin) {
    if (!pin.pinterest_pin_id || !["published", "manual_published"].includes(pin.status)) {
      setError("Only a recorded published Pin with its Pinterest Pin ID can receive manual analytics.");
      return;
    }
    const values = {
      impressions: Number(manualAnalyticsValue(pin, "impressions")),
      saves: Number(manualAnalyticsValue(pin, "saves")),
      outboundClicks: Number(manualAnalyticsValue(pin, "outbound_clicks")),
      pinClicks: Number(manualAnalyticsValue(pin, "pin_clicks")),
    };
    try {
      const metrics = buildManualPinAnalyticsMetrics(values);
      const normalizedMetrics = metrics.all.summary_metrics;
      const period_start = manualAnalyticsValue(pin, "period_start");
      const period_end = manualAnalyticsValue(pin, "period_end");
      if (!/^\d{4}-\d{2}-\d{2}$/.test(period_start) || !/^\d{4}-\d{2}-\d{2}$/.test(period_end) || period_end < period_start) {
        throw new Error("Choose a valid date range with an end date on or after the start date.");
      }
      const { data: existingSnapshot, error: snapshotLookupError } = await supabase.from("pinterest_pin_analytics")
        .select("id,metrics").eq("pin_id", pin.id)
        .eq("period_start", period_start).eq("period_end", period_end).maybeSingle();
      if (snapshotLookupError) throw new Error("Could not check for an existing analytics snapshot: " + snapshotLookupError.message);
      if (existingSnapshot && existingSnapshot.metrics?.jrc_source !== "manual") {
        throw new Error("Pinterest API metrics already exist for this date range. Choose a different range to preserve them.");
      }
      setManualAnalyticsBusy(pin.id); setError(""); setNotice("");
      const { error: taskError } = await supabase.from("agent_tasks").insert({
        task_type: "manual_pin_analytics",
        status: "pending",
        input: {
          pin_id: pin.id,
          pinterest_pin_id: pin.pinterest_pin_id,
          period_start,
          period_end,
          metrics: {
            impressions: normalizedMetrics.IMPRESSION,
            saves: normalizedMetrics.SAVE,
            outbound_clicks: normalizedMetrics.OUTBOUND_CLICK,
            pin_clicks: normalizedMetrics.PIN_CLICK,
          },
          requested_from: "admin_manual_analytics_entry",
        },
      });
      if (taskError) setError("Could not queue manual analytics: " + taskError.message);
      else setNotice("Manual analytics entry queued. After the worker processes it, use Refresh queue to load the saved metrics.");
    } catch (validationError) {
      setError(validationError.message);
    }
    setManualAnalyticsBusy("");
  }

  async function submitTopicSuggestion() {
    const suggestion = topicSuggestion.trim();
    if (!suggestion) return;
    setSuggestionBusy(true);
    setError("");
    setNotice("");
    const { error: taskError } = await supabase.from("agent_tasks").insert({
      task_type: "user_topic_suggestion",
      status: "pending",
      input: { suggestion, requested_from: "phone_quick_suggestion" },
    });
    if (taskError) setError("The agent could not receive that suggestion: " + taskError.message);
    else {
      setTopicSuggestion("");
      setNotice("Suggestion sent. The agent will evaluate it and decide whether it is worth pursuing.");
    }
    setSuggestionBusy(false);
  }

  function change(id, field, value) {
    setForms((current) => ({ ...current, [id]: { ...(current[id] || {}), [field]: value } }));
  }
  function normalizeKeywords(value) {
    const items = Array.isArray(value) ? value : String(value || "").split(",");
    return [...new Set(items.map((item) => String(item).trim()).filter(Boolean))];
  }
  function value(pin, field) {
    return forms[pin.id]?.[field] ?? pin[field] ?? "";
  }
  function manualPinFields(pin) {
    return buildManualPinFields({
      title: value(pin, "title"),
      description: value(pin, "description"),
      keywords: normalizeKeywords(value(pin, "keywords")),
      destinationUrl: value(pin, "destination_url"),
      boardName: boardForPin(pin),
      informational: isInformationalPin(pin),
    });
  }
  function manualPackage(pin) {
    return manualPackageEdits[pin.id] ?? buildManualPinPackage({
      title: value(pin, "title"),
      description: value(pin, "description"),
      keywords: normalizeKeywords(value(pin, "keywords")),
      destinationUrl: value(pin, "destination_url"),
      boardName: boardForPin(pin),
      informational: isInformationalPin(pin),
    });
  }
  function suggestedBoardForPin(pin) {
    const primary = boardForTopic(value(pin, "title"));
    if (primary !== "Everyday Finds" && primary !== "Gift Ideas") return primary;
    const supportingContext = [
      value(pin, "description"),
      value(pin, "creative_angle"),
      normalizeKeywords(value(pin, "keywords")).join(" "),
    ].filter(Boolean).join(" ");
    const secondary = boardForTopic(supportingContext);
    if (secondary !== "Everyday Finds" && secondary !== "Gift Ideas") return secondary;
    return primary;
  }
  function boardForPin(pin) {
    return value(pin, "board_name") || suggestedBoardForPin(pin);
  }
  async function save(pin, ready = false) {
    const title = value(pin, "title").trim();
    const description = value(pin, "description").trim();
    const image_url = value(pin, "image_url").trim();
    const destination_url = value(pin, "destination_url").trim();
    const creative_angle = value(pin, "creative_angle").trim();
    const keywords = normalizeKeywords(value(pin, "keywords"));
    if (ready && isInformationalPin(pin) && !isUsableDailyPinDraft({ ...pin, title, description, creative_angle, keywords })) {
      setError("This informational Pin is held by the copy-quality gate. Improve its market-specific title, description, creative angle, and keywords before approval.");
      return;
    }
    if (ready) {
      const validationErrors = validatePinForApproval({
        title, description, imageUrl: image_url, destinationUrl: destination_url,
        informational: isInformationalPin(pin),
        photoVerified: pin.photo_verified === true,
        artworkVerified: pin.artwork_verified === true || approvedImageAssetUrls.has(image_url),
      });
      if (validationErrors.length) {
        setError(validationErrors.join(" "));
        return;
      }
    } else if (!title || !description) {
      setError("Every Pin needs a title and description.");
      return;
    }
    const needsDestinationConfirmation = requiresDestinationConfirmation(pin, destination_url);
    if (ready && needsDestinationConfirmation && !destinationConfirmed[pin.id]) {
      setError("Please confirm that you checked the destination. A normal retailer link is allowed before affiliate approval; use affiliate links only after the program authorizes them.");
      return;
    }
    setBusy(pin.id); setError(""); setNotice("");
    if (ready) {
      const accessTier = String(import.meta.env.VITE_PINTEREST_ACCESS_TIER || pin.publish_access_tier || "trial").toLowerCase();
      const boardName = boardForPin(pin);
      if (accessTier !== "standard") {
        const { error: updateError } = await supabase.from("pinterest_pins").update({
          title, description, image_url, destination_url: destination_url || null,
          creative_angle, keywords, board_name: boardName, status: "ready",
        }).eq("id", pin.id).in("status", ["draft", "ready"]);
        if (updateError) setError("Approval could not be saved: " + updateError.message);
        else {
          setNotice("Approved. Pinterest Trial access cannot distribute Pins publicly, so your manual upload package is ready below.");
          await load();
        }
        setBusy("");
        return;
      }
      const { error: metadataError } = await supabase.from("pinterest_pins")
        .update({ creative_angle, keywords })
        .eq("id", pin.id).in("status", ["draft", "ready"]);
      if (metadataError) {
        setError("Could not save the edited market angle and keywords: " + metadataError.message);
        setBusy("");
        return;
      }
      const publicBase = import.meta.env.VITE_PUBLIC_SITE_URL?.trim() || null;
      const { error: queueError } = await supabase.rpc("admin_queue_pin_publish", {
        p_pin_id: pin.id,
        p_title: title,
        p_description: description,
        p_image_url: image_url,
        p_destination_url: destination_url || null,
        p_board_name: boardName,
        p_public_base: publicBase,
      });
      if (queueError) setError("Approval could not be queued for publishing: " + queueError.message);
      else {
        setNotice("Approved. Publishing is queued for the " + boardName + " board. The Ubuntu worker will reuse that board or create it, then publish in its configured environment. Trial access creates creator-only Sandbox Pins; public distribution requires Standard access.");
        await load();
      }
    } else {
      const { error: updateError } = await supabase.from("pinterest_pins").update({
        title, description, image_url: image_url || null, destination_url: destination_url || null,
        creative_angle, keywords, board_name: boardForPin(pin), status: "draft",
      }).eq("id", pin.id);
      if (updateError) setError(updateError.message);
      else { setNotice("Pin draft saved."); await load(); }
    }
    setBusy("");
  }

  async function copyPinText(text, label) {
    try {
      await navigator.clipboard.writeText(text || "");
      setCopyNotice(label + " copied.");
      return true;
    } catch {
      setCopyNotice("Clipboard access was blocked by this browser. Select and copy the text manually.");
      return false;
    }
  }

  async function markManualPackageCopied(pin) {
    if (!approvedImageAssetUrls.has(String(pin.image_url || "").trim())) {
      setError("This Pin does not have verified JRC artwork or licensed-photo provenance. It cannot be copied for publishing.");
      return;
    }
    const { data: updated, error: copyError } = await supabase.from("pinterest_pins")
      .update({ manual_upload_copied_at: new Date().toISOString() })
      .eq("id", pin.id).eq("status", "ready").select("id").maybeSingle();
    if (copyError) setError("Market Hunter could not record the copied state: " + copyError.message);
    else if (!updated) setError("This Pin is no longer ready to copy. Refresh the queue before continuing.");
    else {
      setNotice("Moved to Copied — awaiting upload. It will not return to the new-copy queue.");
      await load();
    }
  }

  async function copyManualPackage(pin) {
    if (!approvedImageAssetUrls.has(String(pin.image_url || "").trim())) {
      setError("This Pin does not have verified licensed-photo provenance. It cannot be copied for publishing.");
      return;
    }
    const copied = await copyPinText(manualPackage(pin), "Full Pin package");
    if (copied) await markManualPackageCopied(pin);
  }

  async function markManuallyPublished(pin) {
    const title = value(pin, "title").trim();
    const description = value(pin, "description").trim();
    const image_url = value(pin, "image_url").trim();
    const destination_url = value(pin, "destination_url").trim();
    const photo_verified = pin.photo_verified === true;
    const artwork_verified = pin.artwork_verified === true || approvedImageAssetUrls.has(image_url);
    if (!canRecordManualPublishPin({ ...pin, title, description, image_url, photo_verified, artwork_verified })) {
      setError("Approve this Pin and ensure its required content includes a verified JRC artwork or licensed photo before recording it as manually published.");
      return;
    }
    const uploadDraft = { ...pin, title, description, image_url, destination_url, photo_verified, artwork_verified };
    if (!canManuallyPublishPin(uploadDraft)) {
      setError(isInformationalPin(uploadDraft)
        ? "This informational Pin needs an image, title, and description before it can be marked uploaded."
        : "This commercial Pin needs an image, title, description, and destination before it can be marked uploaded.");
      return;
    }
    setBusy(pin.id); setError(""); setNotice("");
    const manualUrl = manualPinUrls[pin.id]?.trim() || "";
    const verifiedPinterestId = extractPinterestPinId(manualUrl);
    if (!manualUrl) {
      setError("Paste Pinterest Pin URL after posting so Market Hunter can track impressions, saves, and outbound clicks.");
      setBusy("");
      return;
    }
    if (!verifiedPinterestId) {
      setError("Enter a valid Pinterest Pin URL, such as https://www.pinterest.com/pin/123456789/.");
      setBusy("");
      return;
    }
    const { data: updated, error: updateError } = await supabase.from("pinterest_pins").update({
      title, description, image_url, destination_url: destination_url || null,
      status: "manual_published",
      board_name: boardForPin(pin),
      manual_published_at: new Date().toISOString(),
      manual_pinterest_url: manualUrl || null,
      pinterest_pin_id: verifiedPinterestId,
    }).eq("id", pin.id).eq("status", "ready").select("id").maybeSingle();
    if (updateError) setError("Could not record the manual upload: " + updateError.message);
    else if (!updated) setError("This Pin was already updated or is no longer in the manual publishing queue. Refresh before retrying.");
    else {
      setNotice("Manual upload recorded. Analytics sync will use the Pinterest Pin ID you provided to fetch this Pin's metrics; manual uploads remain labeled separately from API-published Pins.");
      await load();
    }
    setBusy("");
  }

  async function rejectPin() {
    if (!rejectTarget) return;
    setBusy(rejectTarget.id); setError(""); setNotice("");
    const { data: saved, error: feedbackError } = await supabase.from("agent_decision_feedback").insert({
      pin_id: rejectTarget.id,
      opportunity_id: rejectTarget.opportunity_id || null,
      decision: "rejected",
      reason_category: rejectCategory,
      reason_notes: rejectNotes.trim() || null,
      opportunity_title_snapshot: rejectTarget.title?.trim() || "(Untitled Pin)",
      niche_snapshot: rejectTarget.board_name || rejectTarget.creative_angle || rejectTarget.pin_type || "Pinterest Pin",
    }).select("id").single();
    if (feedbackError) {
      setError("Could not save the rejection reason: " + feedbackError.message);
      setBusy("");
      return;
    }
    const { data: updated, error: statusError } = await supabase.from("pinterest_pins")
      .update({ status: "rejected" }).eq("id", rejectTarget.id).in("status", ["draft", "ready"]).select("id").maybeSingle();
    if (statusError || !updated) {
      if (saved?.id) await supabase.from("agent_decision_feedback").delete().eq("id", saved.id);
      setError(statusError?.message || "This Pin was already changed. No rejection feedback was retained.");
    } else {
      setNotice("Pin rejected and saved for your weekly/monthly review. Your reason will help us improve future drafts.");
      setRejectTarget(null); setRejectNotes("");
      await load();
    }
    setBusy("");
  }


  async function approveFromSwipe(pin) {
    await save(pin, true);
  }

  async function rejectFromSwipe(pin) {
    setBusy(pin.id); setError(""); setNotice("");
    const { data: saved, error: feedbackError } = await supabase.from("agent_decision_feedback").insert({
      pin_id: pin.id, opportunity_id: pin.opportunity_id || null,
      decision: "rejected", reason_category: "Not useful or compelling for Pinterest",
      reason_notes: "Rejected using the one-tap Pin review; no additional reason supplied.",
      opportunity_title_snapshot: pin.title?.trim() || "(Untitled Pin)",
      niche_snapshot: pin.board_name || pin.creative_angle || pin.pin_type || "Pinterest Pin",
    }).select("id").single();
    if (feedbackError) { setError("Could not save this decision: " + feedbackError.message); setBusy(""); return; }
    const { data: updated, error: statusError } = await supabase.from("pinterest_pins")
      .update({ status: "rejected" }).eq("id", pin.id).in("status", ["draft", "ready"]).select("id").maybeSingle();
    if (statusError || !updated) {
      if (saved?.id) await supabase.from("agent_decision_feedback").delete().eq("id", saved.id);
      setError(statusError?.message || "This Pin was already changed. Refresh and try again.");
    } else { setNotice("Rejected. Your decision was saved."); await load(); }
    setBusy("");
  }

  async function reconcileUnknown(pin, pinExists) {
    const verifiedId = reconcilePinId.trim();
    if (pinExists && !/^\d+$/.test(verifiedId)) {
      setError("Enter the numeric Pinterest Pin ID you verified in your account.");
      return;
    }
    setBusy(pin.id); setError(""); setNotice("");
    const { error: reconcileError } = await supabase.rpc("admin_resolve_pin_publish_unknown", {
      p_pin_id: pin.id,
      p_pin_exists: pinExists,
      p_pinterest_pin_id: pinExists ? verifiedId : null,
    });
    if (reconcileError) setError("Could not reconcile this publishing result: " + reconcileError.message);
    else {
      setNotice(pinExists ? "Verified Pinterest Pin recorded as published." : "No Pin recorded. A safe manual retry is now available.");
      setReconcilePinId("");
      await load();
    }
    setBusy("");
  }

  async function markFeedbackReviewed(id) {
    setBusy(id); setError(""); setNotice("");
    const { error: updateError } = await supabase.from("agent_decision_feedback")
      .update({ reviewed_at: new Date().toISOString() }).eq("id", id);
    if (updateError) setError(updateError.message);
    else { setNotice("Feedback marked reviewed."); await load(); }
    setBusy("");
  }

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white"><div className="mx-auto flex max-w-xl items-center justify-between gap-3 px-4 py-4"><div><Link to="/admin" className="text-xs font-semibold text-orange-600">JRC MARKET HUNTER</Link><h1 className="mt-1 text-xl font-bold text-stone-900">Review Pins</h1><p className="mt-1 text-xs text-stone-500">Check the image and wording. Approve or reject.</p></div><Link to="/admin/agent" className="hidden rounded-lg border border-stone-300 px-3 py-2 text-sm font-semibold sm:inline-flex">Market Hunter</Link></div></header>
      <div className="mx-auto max-w-7xl space-y-4 px-5 py-8">
        <div className="rounded-xl border border-stone-200 bg-white p-3 text-sm text-stone-600">Review each finished Pin. With current Pinterest Trial access, YES approves it and prepares the manual upload package; public API publishing can be enabled when Standard access is available.</div>
        {copyNotice && <div role="status" className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">{copyNotice}</div>}
        {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
        <div className="flex justify-end">
          <button type="button" onClick={load} disabled={loading} className="min-h-10 rounded-lg border border-stone-300 bg-white px-4 text-sm font-semibold text-stone-700 disabled:opacity-50">{loading ? "Refreshing…" : "Refresh queue"}</button>
        </div>
        <section className="mx-auto w-full max-w-5xl rounded-xl border border-stone-200 bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><h2 className="font-bold text-stone-900">Pinterest performance</h2><p className="mt-1 text-xs text-stone-500">Latest saved snapshot per Pin, whether entered manually or synced by Pinterest. Repeated snapshots are not double-counted.</p></div>
            <button type="button" onClick={queueAnalyticsSync} disabled={analyticsSyncBusy} className="min-h-10 rounded-lg border border-stone-300 px-3 text-sm font-semibold disabled:opacity-50">{analyticsSyncBusy ? "Queueing…" : "Refresh analytics"}</button>
          </div>
          {analyticsError ? <p className="mt-3 text-sm text-amber-700">Analytics table could not be read: {analyticsError}</p> : <>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
              {[
                ["Tracked Pins", analyticsSummary.pinCount],
                ["Impressions", analyticsSummary.impressions],
                ["Outbound clicks", analyticsSummary.outboundClicks],
                ["Saves", analyticsSummary.saves],
                ["Pin clicks", analyticsSummary.pinClicks],
              ].map(([label, amount]) => <div key={label} className="rounded-lg bg-stone-50 p-3"><p className="text-xs text-stone-500">{label}</p><p className="mt-1 text-lg font-bold tabular-nums text-stone-900">{Number(amount).toLocaleString()}</p></div>)}
            </div>
            <p className="mt-2 text-xs text-stone-500">Outbound click rate: {analyticsSummary.impressions ? ((analyticsSummary.outboundClicks / analyticsSummary.impressions) * 100).toFixed(2) + "%" : "—"}</p>
            {analyticsPins.length ? <div className="mt-3 space-y-2">
              <h3 className="text-sm font-bold text-stone-800">Top Pins by outbound clicks</h3>
              {analyticsPins.slice(0, 5).map((item) => <div key={item.pin_id} className="flex items-start justify-between gap-3 border-t border-stone-100 pt-2 text-sm">
                <div className="min-w-0"><p className="font-semibold text-stone-800">{item.pin?.title || "Pinterest Pin"}</p><p className="text-xs text-stone-500">{item.pin?.board_name || "Board not recorded"} · {item.metrics.impressions.toLocaleString()} impressions · {item.metrics.saves.toLocaleString()} saves · {item.source}</p></div>
                <p className="shrink-0 font-bold tabular-nums text-stone-900">{item.metrics.outboundClicks.toLocaleString()} clicks</p>
              </div>)}
            </div> : <p className="mt-3 text-sm text-stone-500">No Pin analytics snapshots yet. After posting, save the Pinterest Pin URL. Use Refresh analytics when API access is available, or enter this Pin's metrics manually in its publishing history.</p>}
          </>}
        </section>
        {loading ? <p className="rounded-xl bg-white p-6 text-sm text-stone-500">Loading Pins for review…</p> : (
          <section className="mx-auto w-full max-w-5xl rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            {(() => {
              const pendingPins = pins.filter((pin) => pin.status === "draft");
              const completePins = pendingPins.filter((pin) => pin.image_verified && pin.image_url && pin.title?.trim() && pin.description?.trim() && (isInformationalPin(pin) ? isUsableDailyPinDraft(pin) : Boolean(pin.destination_url)));
              const needsWorkPins = pendingPins.filter((pin) => !completePins.some((readyPin) => readyPin.id === pin.id));
              const scheduledDates = completePins.map((pin) => pin.planned_publish_date).filter(Boolean).sort();
              const today = new Date().toLocaleDateString("en-CA");
              const batchDate = scheduledDates.find((day) => day >= today) || scheduledDates[0] || null;
              const dailyBatch = (batchDate
                ? completePins.filter((pin) => pin.planned_publish_date === batchDate)
                : completePins.slice(0, 5)).sort((a, b) => Number(a.daily_slot_position || 99) - Number(b.daily_slot_position || 99));
              const grouped = dailyBatch.reduce((groups, pin) => {
                const key = boardForPin(pin);
                (groups[key] ||= []).push(pin);
                return groups;
              }, {});
              const groupEntries = Object.entries(grouped).sort(([a],[b]) => a.localeCompare(b));
              if (!dailyBatch.length) return <div className="py-8 text-center"><div className="text-4xl">{needsWorkPins.length ? "🛠️" : "🎉"}</div><h2 className="mt-3 text-xl font-bold text-stone-900">{needsWorkPins.length ? "Drafts are still being finished" : "No Pins waiting for review"}</h2><p className="mt-2 text-sm text-stone-500">{needsWorkPins.length ? "Drafts stay out of your approval batch until their artwork, copy-quality checks, and required destinations pass." : "New completed Pins will appear here when the agent finishes them."}</p>{needsWorkPins.length > 0 && <div className="mt-5 space-y-2 text-left">{needsWorkPins.slice(0, 8).map((draft) => { const missing = []; if (!draft.image_url) missing.push("photo"); else if (!draft.image_verified) missing.push("verified JRC artwork or licensed photo"); if (!draft.title?.trim()) missing.push("title"); if (!draft.description?.trim()) missing.push("description"); if (!isInformationalPin(draft) && !draft.destination_url) missing.push("destination link"); if (isInformationalPin(draft) && !isUsableDailyPinDraft(draft)) missing.push("copy quality gate (market-specific title, description, angle, and keywords)"); return <div key={draft.id} className="rounded-lg border border-amber-200 bg-amber-50 p-3"><p className="font-semibold text-stone-800">{draft.title || "Untitled draft"}</p><p className="mt-1 text-xs text-amber-800">Still needed: {missing.join(", ") || "valid content"}</p></div>; })}</div>}<button onClick={load} className="mt-5 rounded-xl bg-orange-600 px-5 py-3 text-sm font-bold text-white">Check again</button></div>;
              return <>
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><div><h2 className="text-lg font-bold text-stone-900">Today's balanced review batch</h2><p className="text-xs text-stone-500">{batchDate ? "Scheduled " + new Date(batchDate + "T12:00:00").toLocaleDateString() : "Next five completed Pins"} · grouped by Pinterest board</p></div><span className="rounded-full bg-orange-50 px-3 py-1 text-xs font-bold text-orange-800">{dailyBatch.length} to review</span></div>
                <div className="space-y-5">
                  {groupEntries.map(([boardName, boardPins]) => <section key={boardName} className="rounded-xl border border-stone-200 p-3">
                    <div className="mb-3 flex items-center justify-between"><h3 className="font-bold text-stone-900">{boardName}</h3><span className="text-xs text-stone-500">{boardPins.length} Pin{boardPins.length===1?"":"s"}</span></div>
                    <div className="grid gap-3 md:grid-cols-2">
                      {boardPins.map((pin) => <article key={pin.id} className="overflow-hidden rounded-xl border border-stone-200">
                        {pin.image_url && <img src={pin.image_url} alt={pin.title} className="mx-auto max-h-80 w-full bg-stone-50 object-contain"/>}
                        <div className="space-y-2 p-3"><div className="flex items-center justify-between gap-2"><span className="text-xs font-semibold text-stone-500">{isInformationalPin(pin)?"Informational":"Commercial"}</span><span className="text-xs text-stone-500">#{pin.daily_slot_position || "—"}</span></div><h4 className="font-bold text-stone-900">{pin.title}</h4><p className="whitespace-pre-wrap text-sm text-stone-600">{pin.description}</p>{pin.destination_url && <p className="break-all text-xs text-stone-500">{pin.destination_url}</p>}
                          {requiresDestinationConfirmation(pin) && <label className="flex items-start gap-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-900"><input type="checkbox" checked={!!destinationConfirmed[pin.id]} onChange={(event) => setDestinationConfirmed((current) => ({ ...current, [pin.id]: event.target.checked }))} className="mt-0.5"/>I checked this destination. It is a valid retailer destination; if it is an affiliate link, JRC is approved to use it.</label>}
                          <div className="grid grid-cols-2 gap-2 pt-1"><button onClick={() => rejectFromSwipe(pin)} disabled={!!busy} className="min-h-11 rounded-lg border border-red-200 font-bold text-red-700">Reject</button><button onClick={() => approveFromSwipe(pin)} disabled={!!busy} className="min-h-11 rounded-lg bg-emerald-600 font-bold text-white disabled:opacity-40">Approve</button></div>
                        </div>
                      </article>)}
                    </div>
                  </section>)}
                </div>
                {needsWorkPins.length>0 && <p className="mt-4 text-xs text-stone-500">{needsWorkPins.length} additional drafts are incomplete and are being kept out of this batch.</p>}
              </>;
            })()}
          </section>
        )}
        <section className="rounded-xl border border-stone-200 bg-white p-3">
          <label htmlFor="topic-suggestion" className="block text-sm font-bold text-stone-900">Have an idea for the agent?</label>
          <p className="mt-1 text-xs text-stone-500">Send a topic or product idea. The agent decides whether it is worth pursuing.</p>
          <div className="mt-2 flex gap-2">
            <input id="topic-suggestion" value={topicSuggestion} onChange={(event) => setTopicSuggestion(event.target.value)} maxLength={180} placeholder="e.g. dog beds for older dogs" className="min-h-11 min-w-0 flex-1 rounded-lg border border-stone-300 px-3 text-sm" />
            <button type="button" onClick={submitTopicSuggestion} disabled={suggestionBusy || !topicSuggestion.trim()} className="min-h-11 rounded-lg bg-stone-900 px-4 text-sm font-bold text-white disabled:opacity-40">{suggestionBusy ? "Sending…" : "Send"}</button>
          </div>
        </section>
        <a href="/admin/post" className="mx-auto block w-full max-w-5xl rounded-xl bg-stone-900 p-3 text-center text-sm font-bold text-white">Open posting page (approved Pins by board)</a>
        {pins.some((pin) => pin.status === "ready" && !pin.image_verified) && <p className="mx-auto max-w-5xl rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">Some previously approved Pins use images without verified JRC artwork or licensed-photo provenance. They are excluded from the upload queue.</p>}
        {pins.filter((pin) => pin.status === "ready" && !pin.manual_upload_copied_at && pin.image_verified).length > 0 && <section className="mx-auto w-full max-w-5xl rounded-2xl border border-emerald-200 bg-white p-4">
          <h2 className="font-bold text-stone-900">Approved — ready to copy</h2><p className="mt-1 text-xs text-stone-500">Grouped by board so your morning upload batch is organized. Copying a package moves it to the awaiting-upload list.</p>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
          {Object.entries(pins.filter((pin) => pin.status === "ready" && !pin.manual_upload_copied_at && pin.image_verified).reduce((groups, pin) => { const boardName = boardForPin(pin); (groups[boardName] ||= []).push(pin); return groups; }, {})).sort(([a], [b]) => a.localeCompare(b)).map(([boardName, boardPins]) => <section key={boardName} className="space-y-2">
            <h3 className="border-b border-stone-200 pb-1 text-sm font-bold text-stone-700">{boardName} <span className="font-normal text-stone-400">({boardPins.length})</span></h3>
            <div className="grid gap-3 md:grid-cols-2">
            {boardPins.map((pin) => (
          <article key={pin.id} className="rounded-xl border border-stone-200 p-3">
            <div className="mb-3">
              <h3 className="font-bold text-stone-900">{pin.title}</h3>
              <p className="mt-1 text-xs text-stone-500">{boardForPin(pin)} · {isInformationalPin(pin) ? "Informational" : "Commercial"}</p>
            </div>
            <img src={pin.image_url} alt={pin.title} className="mx-auto max-h-[55vh] w-full object-contain" />
            <h3 className="mt-3 font-bold text-stone-900">{pin.title}</h3>
            <p className="mt-1 whitespace-pre-wrap text-sm text-stone-600">{pin.description}</p>
            {manualPinFields(pin).hashtags && <p className="mt-1 text-xs text-stone-500">Hashtags: {manualPinFields(pin).hashtags}</p>}
            <p className="mt-2 text-xs text-stone-500">Board: {boardForPin(pin)}</p><p className="mt-1 text-xs text-stone-500">Copy each field into its matching Pinterest box. Save the image, select this board, then mark the fields copied below.</p>
            {pin.destination_url && <p className="mt-1 break-all text-xs text-stone-500">Destination: {pin.destination_url}</p>}
            <label className="mt-3 block text-xs text-stone-500">Pinterest Pin URL after posting (required for analytics)</label>
            <input value={manualPinUrls[pin.id] || ""} onChange={(event) => setManualPinUrls((current) => ({ ...current, [pin.id]: event.target.value }))} placeholder="Paste Pinterest Pin URL" className="min-h-10 w-full rounded-lg border border-stone-300 px-3 text-sm" />
            <div className="mt-3 grid grid-cols-2 gap-2">
              <button type="button" onClick={() => copyPinText(manualPinFields(pin).title, "Title")} className="min-h-11 rounded-lg border border-stone-300 px-3 text-sm font-semibold">1 · Copy title</button>
              <button type="button" onClick={() => { const fields = manualPinFields(pin); copyPinText([fields.description, fields.hashtags].filter(Boolean).join("\n\n"), "Description + hashtags"); }} className="min-h-11 rounded-lg border border-stone-300 px-3 text-sm font-semibold">2 · Copy description</button>
              {value(pin, "destination_url") && <button type="button" onClick={() => copyPinText(value(pin, "destination_url"), "Destination link")} className="min-h-11 rounded-lg border border-stone-300 px-3 text-sm font-semibold">3 · Copy link</button>}
              <button type="button" onClick={() => copyPinText(manualPinFields(pin).boardName, "Board name")} className="min-h-11 rounded-lg border border-stone-300 px-3 text-sm font-semibold">Copy board name</button>
              <a href={pin.image_url} target="_blank" rel="noreferrer" className="flex min-h-11 items-center justify-center rounded-lg border border-stone-300 px-3 text-sm font-semibold text-stone-700">Open image to save</a>
              <button type="button" onClick={() => markManualPackageCopied(pin)} className="min-h-11 rounded-lg bg-sky-700 px-3 text-sm font-bold text-white">I copied all fields — awaiting upload</button>
            </div>
            <button type="button" onClick={() => markManuallyPublished(pin)} disabled={!!busy || !canRecordManualPublishPin(pin)} className="mt-2 min-h-11 w-full rounded-lg bg-sky-700 px-4 text-sm font-bold text-white disabled:opacity-40">I posted this Pin</button>
          </article>
        ))}
            </div>
          </section>)}
          </div>
        </section>}
        {pins.filter((pin) => pin.status === "ready" && pin.manual_upload_copied_at && pin.image_verified).length > 0 && <section className="mx-auto w-full max-w-5xl rounded-xl border border-sky-200 bg-white p-4">
          <h2 className="font-bold text-stone-900">Copied — awaiting upload</h2><p className="mt-1 text-xs text-stone-500">These packages have been copied and won't return to the new-copy queue. Upload them when ready, then record the Pinterest Pin URL.</p>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
          {pins.filter((pin) => pin.status === "ready" && pin.manual_upload_copied_at && pin.image_verified).map((pin) => <article key={pin.id} className="rounded-xl border border-stone-200 p-3">
            <img src={pin.image_url} alt={pin.title} className="mx-auto max-h-72 w-full object-contain"/>
            <h3 className="mt-2 font-bold">{pin.title}</h3><p className="text-xs text-stone-500">{boardForPin(pin)} · Copied {new Date(pin.manual_upload_copied_at).toLocaleString()}</p>
            <p className="mt-1 whitespace-pre-wrap text-sm text-stone-600">{pin.description}</p>
            {pin.destination_url && <p className="mt-1 break-all text-xs text-stone-500">{pin.destination_url}</p>}
            <label className="mt-3 block text-xs text-stone-500">Pinterest Pin URL after posting (required for analytics)</label>
            <input value={manualPinUrls[pin.id] || ""} onChange={(event) => setManualPinUrls((current) => ({ ...current, [pin.id]: event.target.value }))} placeholder="Paste Pinterest Pin URL" className="min-h-10 w-full rounded-lg border border-stone-300 px-3 text-sm"/>
            <div className="mt-2 grid grid-cols-2 gap-2"><button type="button" onClick={() => copyManualPackage(pin)} className="min-h-10 rounded-lg border px-3 text-sm">Copy details again</button><a href={pin.image_url} target="_blank" rel="noreferrer" className="flex min-h-10 items-center justify-center rounded-lg border px-3 text-sm">Open image</a></div>
            <button type="button" onClick={() => markManuallyPublished(pin)} disabled={!!busy || !canRecordManualPublishPin(pin)} className="mt-2 min-h-10 w-full rounded-lg bg-sky-700 px-3 text-sm font-bold text-white">I posted this Pin</button>
          </article>)}
          </div>
        </section>}
        <details className="rounded-xl border border-stone-200 bg-white p-4">
          <summary className="cursor-pointer font-semibold text-stone-700">Publishing history and advanced Pin controls</summary>
          <div className="mt-4 space-y-4">
            {pins.filter((pin) => !["draft", "ready"].includes(pin.status)).map((pin) => (
          <article key={pin.id} className="rounded-xl border border-stone-200 bg-white p-5">
            <div className="mb-3 flex flex-wrap items-center gap-2"><span className="rounded-full bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600">{pin.status}</span><span className="text-xs text-stone-500">{pin.creative_angle || pin.pin_type || "Pin draft"}</span><span className="rounded-full bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-800">Board: {boardForPin(pin)}</span>{pin.planned_publish_date && <span className="rounded-full bg-indigo-50 px-2 py-1 text-xs font-semibold text-indigo-800">Plan: {new Date(`${pin.planned_publish_date}T12:00:00`).toLocaleDateString()} · {(pin.daily_slot || "commercial") === "informational" ? "Info" : "Commercial"} #{pin.daily_slot_position || "—"}</span>}</div>
            {pin.status === "manual_published" && <p className="mb-3 rounded-lg bg-sky-50 p-3 text-sm text-sky-800">Uploaded manually · {pin.manual_published_at ? new Date(pin.manual_published_at).toLocaleString() : "date not recorded"}{pin.manual_pinterest_url ? <> · <a href={pin.manual_pinterest_url} target="_blank" rel="noreferrer" className="underline">View Pin</a></> : ""}</p>}
            {value(pin, "image_url") && <img src={value(pin, "image_url")} alt={value(pin, "title")} className="mb-4 max-h-96 w-auto rounded-lg border border-stone-200 object-contain" />}
            {["draft", "ready"].includes(pin.status) && (
              <section className="mb-4 rounded-xl border border-blue-200 bg-blue-50 p-4">
                <h2 className="font-bold text-stone-900">Manual upload package</h2>
                <p className="mt-1 text-xs text-stone-600">Use these details to create the Pin in Pinterest while API public publishing is unavailable. {isInformationalPin(pin) ? "This informational Pin does not need a destination link." : "Check the retailer destination before posting."}</p>
                <label className="mt-3 block text-xs font-semibold text-stone-700">Editable Pinterest copy package
                  <textarea rows="9" value={manualPackage(pin)} onChange={(event) => setManualPackageEdits((current) => ({ ...current, [pin.id]: event.target.value }))} className="mt-1 w-full rounded-lg border border-blue-200 bg-white p-3 text-sm font-normal text-stone-800" />
                </label>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" onClick={() => copyPinText(value(pin, "title"), "Title")} className="min-h-10 rounded-lg bg-white px-3 text-sm font-semibold">Copy title</button>
                  <button type="button" onClick={() => { const fields = manualPinFields(pin); copyPinText([fields.description, fields.hashtags].filter(Boolean).join("\n\n"), "Description + hashtags"); }} className="min-h-10 rounded-lg bg-white px-3 text-sm font-semibold">Copy description + hashtags</button>
                  {value(pin, "destination_url") && <button type="button" onClick={() => copyPinText(value(pin, "destination_url"), "Destination link")} className="min-h-10 rounded-lg bg-white px-3 text-sm font-semibold">Copy destination link</button>}
                  <button type="button" onClick={() => copyPinText(boardForPin(pin), "Board name")} className="min-h-10 rounded-lg bg-white px-3 text-sm font-semibold">Copy board</button>
                  <button type="button" onClick={() => copyPinText(manualPackage(pin), "Full Pin package")} className="min-h-10 rounded-lg bg-blue-700 px-3 text-sm font-bold text-white">Copy all details</button>
                  {value(pin, "image_url") && <a href={value(pin, "image_url")} target="_blank" rel="noreferrer" className="inline-flex min-h-10 items-center rounded-lg border border-blue-300 bg-white px-3 text-sm font-semibold">Open image to save</a>}
                </div>
                <label className="mt-3 block text-xs font-semibold text-stone-700">Pinterest Pin URL after upload (required for tracking)
                  <input value={manualPinUrls[pin.id] ?? ""} onChange={(e) => setManualPinUrls((current) => ({...current, [pin.id]: e.target.value}))} placeholder="https://www.pinterest.com/pin/..." required className="mt-1 min-h-10 w-full rounded-lg border border-stone-300 bg-white px-3 text-sm font-normal"/>
                </label>
                <button type="button" onClick={() => markManuallyPublished(pin)} disabled={!!busy || !manualPinUrls[pin.id]?.trim() || !canRecordManualPublishPin({ ...pin, title: value(pin, "title"), description: value(pin, "description"), image_url: value(pin, "image_url"), destination_url: value(pin, "destination_url") })} className="mt-3 min-h-11 rounded-lg bg-sky-700 px-4 text-sm font-bold text-white disabled:opacity-40">Mark as Published</button>
              </section>
            )}
            {pin.status === "published" && pin.pinterest_url && <p className="mb-3 text-sm text-emerald-700">Pin created via {pin.publish_environment === "sandbox" ? "Sandbox API (test only)" : pin.publish_access_tier === "standard" ? "Production API · Standard access" : "Production API · Trial access (creator-only)"} · <a href={pin.pinterest_url} target="_blank" rel="noreferrer" className="font-semibold underline">View Pin on Pinterest</a></p>}
            {["published", "manual_published"].includes(pin.status) && pin.pinterest_pin_id && <details className="mb-4 rounded-xl border border-sky-200 bg-sky-50 p-3">
              <summary className="cursor-pointer text-sm font-semibold text-sky-900">Enter analytics manually (no API access needed)</summary>
              <p className="mt-2 text-xs text-sky-800">Use this Pin's own Pinterest Analytics numbers, not board totals. Enter cumulative metrics for the selected period. Manual entries are labeled separately from API snapshots.</p>
              <div className="mt-3 grid grid-cols-2 gap-2">
                <label className="text-xs font-semibold text-stone-600">From<input type="date" value={manualAnalyticsValue(pin, "period_start")} onChange={(event) => changeManualAnalytics(pin, "period_start", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
                <label className="text-xs font-semibold text-stone-600">Through<input type="date" value={manualAnalyticsValue(pin, "period_end")} onChange={(event) => changeManualAnalytics(pin, "period_end", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
                <label className="text-xs font-semibold text-stone-600">Impressions<input type="number" min="0" step="1" value={manualAnalyticsValue(pin, "impressions")} onChange={(event) => changeManualAnalytics(pin, "impressions", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
                <label className="text-xs font-semibold text-stone-600">Saves<input type="number" min="0" step="1" value={manualAnalyticsValue(pin, "saves")} onChange={(event) => changeManualAnalytics(pin, "saves", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
                <label className="text-xs font-semibold text-stone-600">Outbound clicks<input type="number" min="0" step="1" value={manualAnalyticsValue(pin, "outbound_clicks")} onChange={(event) => changeManualAnalytics(pin, "outbound_clicks", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
                <label className="text-xs font-semibold text-stone-600">Pin clicks<input type="number" min="0" step="1" value={manualAnalyticsValue(pin, "pin_clicks")} onChange={(event) => changeManualAnalytics(pin, "pin_clicks", event.target.value)} className="mt-1 min-h-10 w-full rounded-lg border bg-white px-2"/></label>
              </div>
              <button type="button" onClick={() => queueManualAnalytics(pin)} disabled={manualAnalyticsBusy === pin.id} className="mt-3 min-h-10 w-full rounded-lg bg-sky-700 px-3 text-sm font-bold text-white disabled:opacity-50">{manualAnalyticsBusy === pin.id ? "Saving…" : "Save manual analytics"}</button>
            </details>}
            <div className="mb-3 rounded-lg border border-orange-200 bg-orange-50 p-3">
              <label className="block text-xs font-bold text-stone-800">Destination Pinterest board
                <select value={boardForPin(pin)} onChange={(e) => change(pin.id, "board_name", e.target.value)} className="mt-1 min-h-11 w-full rounded-lg border border-orange-300 bg-white px-3 text-sm font-semibold text-stone-900">
                  {[...new Set([...BOARD_NAMES, ...registeredBoards, boardForPin(pin)])].sort((a, b) => a.localeCompare(b)).map((name) => <option key={name} value={name}>{name}</option>)}
                </select>
              </label>
              <p className="mt-1 text-xs text-stone-600">{KNOWN_EXISTING_BOARDS.includes(boardForPin(pin)) ? "This matches one of your three existing boards." : "NEW BOARD: if you have not already created it, create this exact public board in Pinterest before uploading."} {boardDescriptionForName(boardForPin(pin))}</p>
              {suggestedBoardForPin(pin) !== boardForPin(pin) && <div className="mt-2 rounded-lg border border-sky-200 bg-sky-50 p-3">
                <p className="text-xs text-sky-900"><span className="font-bold">Market Hunter recommendation:</span> {suggestedBoardForPin(pin)}</p>
                <p className="mt-1 text-xs text-sky-800">{boardDescriptionForName(suggestedBoardForPin(pin))}</p>
                <button type="button" onClick={() => change(pin.id, "board_name", suggestedBoardForPin(pin))} className="mt-2 min-h-9 rounded-lg border border-sky-300 bg-white px-3 text-xs font-bold text-sky-900">Use recommended board</button>
              </div>}
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <label className="text-xs font-semibold text-stone-600">Pin title<input value={value(pin, "title")} maxLength={100} onChange={(e) => change(pin.id, "title", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              <label className="text-xs font-semibold text-stone-600">Image URL<input value={value(pin, "image_url")} onChange={(e) => change(pin.id, "image_url", e.target.value)} placeholder="Generated image URL" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              <label className="text-xs font-semibold text-stone-600 md:col-span-2">Description<textarea rows="3" maxLength={500} value={value(pin, "description")} onChange={(e) => change(pin.id, "description", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
              {isInformationalPin(pin) && <>
                <label className="text-xs font-semibold text-stone-600 md:col-span-2">Creative angle<input value={value(pin, "creative_angle")} onChange={(e) => change(pin.id, "creative_angle", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <label className="text-xs font-semibold text-stone-600 md:col-span-2">Keywords (comma-separated)<input value={Array.isArray(value(pin, "keywords")) ? value(pin, "keywords").join(", ") : value(pin, "keywords")} onChange={(e) => change(pin.id, "keywords", e.target.value)} className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
                <p className="text-xs text-stone-500 md:col-span-2">These market-specific fields are part of the copy-quality check. Save the draft after editing, then approve it once the quality gate passes.</p>
              </>}
              <label className="text-xs font-semibold text-stone-600 md:col-span-2">Destination URL {isInformationalPin(pin) ? "(optional for informational Pins)" : "(required)"}<input value={value(pin, "destination_url")} onChange={(e) => { change(pin.id, "destination_url", e.target.value); setDestinationConfirmed((current) => ({ ...current, [pin.id]: false })); }} placeholder="Amazon or another verified retailer destination (affiliate links only after approval)" className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm font-normal"/></label>
            </div>
            {(!isInformationalPin(pin) || value(pin, "destination_url").trim()) && <label className="mt-4 flex items-start gap-2 text-sm text-stone-700"><input type="checkbox" checked={!!destinationConfirmed[pin.id]} onChange={(e) => setDestinationConfirmed((current) => ({ ...current, [pin.id]: e.target.checked }))} className="mt-1"/>I checked this destination. It is a valid retailer destination; if it is an affiliate link, JRC is approved to use it.</label>}
            {pin.publish_error && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{pin.publish_error}</p>}{pin.status === "publish_unknown" && <section className="mt-3 space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"><p className="font-semibold">Publishing outcome is unknown. Check the {pin.publish_environment === "sandbox" ? "Pinterest Sandbox" : pin.publish_access_tier === "standard" ? "Pinterest production" : "Pinterest account (Trial-created Pins are creator-only Sandbox entities)"} and matching board before doing anything else.</p><label className="block text-xs font-semibold">If you find the Pin, enter its numeric Pinterest Pin ID<input value={reconcilePinId} onChange={(event) => setReconcilePinId(event.target.value)} inputMode="numeric" placeholder="Pinterest Pin ID" className="mt-1 min-h-10 w-full rounded-lg border border-amber-300 bg-white px-3 text-sm font-normal"/></label><div className="flex flex-wrap gap-2"><button onClick={() => reconcileUnknown(pin, true)} disabled={!!busy || !reconcilePinId.trim()} className="min-h-10 rounded-lg bg-emerald-700 px-3 text-xs font-bold text-white">Confirm Pin exists</button><button onClick={() => reconcileUnknown(pin, false)} disabled={!!busy} className="min-h-10 rounded-lg border border-amber-400 bg-white px-3 text-xs font-bold">I checked — no Pin exists</button></div></section>}{pin.status === "manual_published" && <p className="mt-2 text-sm text-sky-700">Manual upload recorded. If the Pinterest Pin URL was saved and API analytics access is configured, the worker can sync its performance metrics too.</p>}{pin.status === "queued" && <p className="mt-3 text-sm text-blue-700">Waiting for the Ubuntu worker and authorized Pinterest connection.</p>}{pin.status === "publishing" && <p className="mt-3 text-sm text-blue-700">Pinterest publishing is in progress.</p>}{pin.status === "publish_failed" && <p className="mt-3 text-sm text-red-700">Pinterest reported a definite failure. Fix the issue, then you can approve again.</p>}
            <div className="mt-4 flex flex-wrap gap-2">
              <button onClick={() => save(pin, false)} disabled={!!busy || !["draft", "ready", "publish_failed"].includes(pin.status)} className="min-h-11 rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700">Save draft</button>
              <button onClick={() => save(pin, true)} disabled={!!busy || !["draft", "ready", "publish_failed"].includes(pin.status)} className="min-h-11 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-40">{busy === pin.id ? "Queuing…" : pin.status === "publish_failed" ? "Retry publishing" : "Approve & publish"}</button>
              {["draft", "ready"].includes(pin.status) && <button onClick={() => { setRejectTarget(pin); setRejectCategory("Graphic or layout is not good enough"); setRejectNotes(""); }} disabled={!!busy} className="min-h-11 rounded-lg border border-red-200 px-4 py-2 text-sm font-semibold text-red-700">Reject & explain why</button>}
            </div>
          </article>
        ))}
          </div>
        </details>
        {rejectTarget && <section className="rounded-xl border border-amber-300 bg-amber-50 p-5">
          <h2 className="font-bold text-stone-900">What needs to improve?</h2>
          <p className="mt-1 text-sm text-stone-600">{rejectTarget.title || "Untitled Pin"}</p>
          <label className="mt-3 block text-sm font-semibold text-stone-700">Main reason
            <select value={rejectCategory} onChange={(event) => setRejectCategory(event.target.value)} className="mt-1 min-h-11 w-full rounded-lg border border-stone-300 bg-white px-3">
              <option>Graphic or layout is not good enough</option>
              <option>Photo is awkward, obscured, or unrelated</option>
              <option>Text is hard to read or poorly arranged</option>
              <option>Title or description is weak</option>
              <option>Wrong product or topic</option>
              <option>Facts or claims are not trustworthy</option>
              <option>Not useful or compelling for Pinterest</option>
              <option>Duplicate or too similar to another Pin</option>
              <option>Destination or affiliate route is not right</option>
              <option>Other</option>
            </select>
          </label>
          <label className="mt-3 block text-sm font-semibold text-stone-700">What should change? (optional)
            <textarea value={rejectNotes} onChange={(event) => setRejectNotes(event.target.value)} rows={3} maxLength={1000} placeholder="Tell us what was wrong and what a better Pin should do…" className="mt-1 w-full rounded-lg border border-stone-300 bg-white p-3 text-sm font-normal"/>
          </label>
          <div className="mt-3 flex flex-wrap gap-2">
            <button onClick={rejectPin} disabled={!!busy} className="min-h-11 rounded-lg bg-stone-900 px-4 py-2 text-sm font-bold text-white">{busy === rejectTarget.id ? "Saving…" : "Save reason & reject Pin"}</button>
            <button onClick={() => setRejectTarget(null)} disabled={!!busy} className="min-h-11 rounded-lg border border-stone-300 bg-white px-4 py-2 text-sm font-semibold">Cancel</button>
          </div>
        </section>}
        <section className="hidden sm:block rounded-xl border border-stone-200 bg-white p-5">
          <div className="flex items-center justify-between gap-3"><div><h2 className="font-bold text-stone-900">Pin improvement history</h2><p className="mt-1 text-sm text-stone-500">Rejections and feedback from the selected period.</p></div><div className="flex items-center gap-1"><button onClick={() => setFeedbackWindow(7)} className={feedbackWindow === 7 ? "rounded-lg bg-stone-900 px-2 py-1 text-xs font-semibold text-white" : "rounded-lg bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600"}>7 days</button><button onClick={() => setFeedbackWindow(30)} className={feedbackWindow === 30 ? "rounded-lg bg-stone-900 px-2 py-1 text-xs font-semibold text-white" : "rounded-lg bg-stone-100 px-2 py-1 text-xs font-semibold text-stone-600"}>30 days</button><span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-bold text-stone-700">{feedback.length}</span></div></div>
          {feedback.length === 0 ? <p className="mt-3 text-sm text-stone-500">No rejected Pins recorded yet. Reasons you give will appear here.</p> : <div className="mt-3 space-y-3">
            {feedback.map((item) => <article key={item.id} className="rounded-lg border border-stone-200 p-3">
              <div className="flex items-start justify-between gap-2"><div><p className="font-semibold text-stone-900">{item.opportunity_title_snapshot}</p><p className="text-xs text-stone-500">{item.niche_snapshot || "Pin"} · {new Date(item.created_at).toLocaleDateString()}</p></div><span className="shrink-0 rounded-full bg-stone-100 px-2 py-1 text-xs text-stone-600">{item.reviewed_at ? "Reviewed" : "To review"}</span></div>
              <p className="mt-2 text-sm font-medium text-stone-700">{item.reason_category}</p>
              {item.reason_notes && <p className="mt-1 whitespace-pre-wrap text-sm text-stone-600">{item.reason_notes}</p>}
              {!item.reviewed_at && <button onClick={() => markFeedbackReviewed(item.id)} disabled={!!busy} className="mt-2 min-h-10 rounded-lg border border-stone-300 px-3 text-xs font-semibold text-stone-700">Mark reviewed</button>}
            </article>)}
          </div>}
        </section>
        <button onClick={load} className="min-h-11 rounded-lg border border-stone-300 bg-white px-4 py-2 text-sm font-semibold">Refresh drafts</button>
      </div>
    </main>
  );
}