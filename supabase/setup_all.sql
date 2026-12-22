-- JRC Market Hunter: consolidated database setup
-- Run this entire file once in the Supabase SQL Editor.
-- Includes the base schema prerequisite plus every agent migration through 202612190004 in order. The individual files remain the source-of-truth history.
-- Prerequisite: the existing JRC base schema migration 202611010001_initial_schema.sql
-- must already be applied. Do not also run the individual agent migrations after this.


-- ============================================================================
-- 202612060001_agent_market_hunter.sql
-- ============================================================================

-- JRC Agent foundation: opportunity memory and enriched Pin workflow.
-- Safe to apply after 202611010001_initial_schema.sql.

CREATE TABLE IF NOT EXISTS public.agent_research_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_type TEXT NOT NULL DEFAULT 'market_scan',
  status TEXT NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued','running','completed','failed','cancelled')),
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  summary TEXT,
  metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.agent_opportunities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  niche TEXT NOT NULL,
  opportunity_title TEXT NOT NULL,
  opportunity_type TEXT NOT NULL DEFAULT 'evergreen'
    CHECK (opportunity_type IN ('evergreen','seasonal','informational')),
  score NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (score >= 0 AND score <= 100),
  score_explanation JSONB NOT NULL DEFAULT '{}'::jsonb,
  evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
  source_urls TEXT[] NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'discovered'
    CHECK (status IN ('discovered','researching','approved','rejected','covered','archived')),
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (niche, opportunity_title)
);

CREATE TABLE IF NOT EXISTS public.agent_research_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID REFERENCES public.agent_research_runs(id) ON DELETE SET NULL,
  opportunity_id UUID REFERENCES public.agent_opportunities(id) ON DELETE SET NULL,
  source_name TEXT NOT NULL,
  source_url TEXT,
  headline TEXT NOT NULL,
  summary TEXT,
  observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS opportunity_id UUID REFERENCES public.agent_opportunities(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS pin_type TEXT NOT NULL DEFAULT 'commercial'
    CHECK (pin_type IN ('commercial','informational','seasonal')),
  ADD COLUMN IF NOT EXISTS board_name TEXT,
  ADD COLUMN IF NOT EXISTS destination_url TEXT,
  ADD COLUMN IF NOT EXISTS match_score NUMERIC(5,2),
  ADD COLUMN IF NOT EXISTS creative_angle TEXT,
  ADD COLUMN IF NOT EXISTS keywords TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS agent_generated BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS idx_agent_opportunities_score
  ON public.agent_opportunities(score DESC, last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_opportunities_status
  ON public.agent_opportunities(status);
CREATE INDEX IF NOT EXISTS idx_agent_research_items_run
  ON public.agent_research_items(run_id);
CREATE INDEX IF NOT EXISTS idx_pinterest_pins_opportunity
  ON public.pinterest_pins(opportunity_id);

ALTER TABLE public.agent_research_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_research_items ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Admins manage agent research runs" ON public.agent_research_runs;
CREATE POLICY "Admins manage agent research runs"
  ON public.agent_research_runs FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS "Admins manage agent opportunities" ON public.agent_opportunities;
CREATE POLICY "Admins manage agent opportunities"
  ON public.agent_opportunities FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS "Admins manage agent research items" ON public.agent_research_items;
CREATE POLICY "Admins manage agent research items"
  ON public.agent_research_items FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

GRANT SELECT, INSERT, UPDATE, DELETE ON
  public.agent_research_runs,
  public.agent_opportunities,
  public.agent_research_items
TO authenticated;

-- Worker access is server-side only. Never expose the service-role key to the browser.

-- ============================================================================
-- 202612060002_product_scout.sql
-- ============================================================================

-- JRC Product Scout: product candidates and human-verified listing evidence.
-- Amazon pages are not scraped. The worker creates search leads; listing facts are
-- entered from an authorized API or checked by a human against the live listing.

CREATE TABLE IF NOT EXISTS public.agent_product_candidates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id UUID REFERENCES public.agent_opportunities(id) ON DELETE SET NULL,
  product_title TEXT NOT NULL,
  brand TEXT,
  marketplace TEXT NOT NULL DEFAULT 'amazon.com',
  amazon_search_url TEXT NOT NULL,
  amazon_url TEXT,
  asin TEXT,
  product_image_url TEXT,
  product_image_source TEXT,
  price NUMERIC(10,2),
  currency TEXT NOT NULL DEFAULT 'USD',
  rating NUMERIC(3,2) CHECK (rating IS NULL OR (rating >= 0 AND rating <= 5)),
  review_count INTEGER CHECK (review_count IS NULL OR review_count >= 0),
  delivery_estimate TEXT,
  listing_evidence_url TEXT,
  listing_verified_at TIMESTAMPTZ,
  affiliate_status TEXT NOT NULL DEFAULT 'unknown'
    CHECK (affiliate_status IN ('unknown','eligible','ineligible','not_approved')),
  commission_rate NUMERIC(5,2),
  status TEXT NOT NULL DEFAULT 'needs_listing_review'
    CHECK (status IN ('needs_listing_review','researching','verified','rejected','pin_drafts_created')),
  research_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS product_candidate_id UUID
    REFERENCES public.agent_product_candidates(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_agent_product_candidates_status
  ON public.agent_product_candidates(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_product_candidates_opportunity
  ON public.agent_product_candidates(opportunity_id);

ALTER TABLE public.agent_product_candidates ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Admins manage agent product candidates" ON public.agent_product_candidates;
CREATE POLICY "Admins manage agent product candidates"
  ON public.agent_product_candidates FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());
GRANT SELECT, INSERT, UPDATE, DELETE ON public.agent_product_candidates TO authenticated;

DROP TRIGGER IF EXISTS agent_product_candidates_updated_at ON public.agent_product_candidates;
CREATE TRIGGER agent_product_candidates_updated_at
  BEFORE UPDATE ON public.agent_product_candidates
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Publicly readable generated Pin assets; writes remain admin/worker-only.
INSERT INTO storage.buckets (id, name, public)
VALUES ('jrc-pins', 'jrc-pins', TRUE)
ON CONFLICT (id) DO UPDATE SET public = TRUE;

DROP POLICY IF EXISTS "Public can view JRC pin assets" ON storage.objects;
CREATE POLICY "Public can view JRC pin assets"
  ON storage.objects FOR SELECT
  USING (bucket_id = 'jrc-pins');

DROP POLICY IF EXISTS "Admins manage JRC pin assets" ON storage.objects;
CREATE POLICY "Admins manage JRC pin assets"
  ON storage.objects FOR ALL TO authenticated
  USING (bucket_id = 'jrc-pins' AND public.is_admin())
  WITH CHECK (bucket_id = 'jrc-pins' AND public.is_admin());

-- ============================================================================
-- 202612060003_research_signal_product_scout.sql
-- ============================================================================

-- Link exploratory product candidates back to the raw research signal that inspired them.
-- Existing opportunity-based Product Scout records remain unchanged.
ALTER TABLE public.agent_product_candidates
  ADD COLUMN IF NOT EXISTS research_item_id UUID
    REFERENCES public.agent_research_items(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_agent_product_candidates_research_item
  ON public.agent_product_candidates(research_item_id);

-- ============================================================================
-- 202612060004_amazon_signal_evidence.sql
-- ============================================================================

-- Preserve manually observed Amazon shopping signals separately from verified listing facts.
-- These fields record research evidence; they do not verify a listing or permit Pin generation.
ALTER TABLE public.agent_product_candidates
  ADD COLUMN IF NOT EXISTS bought_last_month TEXT,
  ADD COLUMN IF NOT EXISTS amazon_choice BOOLEAN NOT NULL DEFAULT FALSE,
  ADD COLUMN IF NOT EXISTS regular_price NUMERIC(10,2),
  ADD COLUMN IF NOT EXISTS deal_price NUMERIC(10,2),
  ADD COLUMN IF NOT EXISTS deal_label TEXT,
  ADD COLUMN IF NOT EXISTS signal_evidence_url TEXT,
  ADD COLUMN IF NOT EXISTS signals_observed_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS signal_evidence_note TEXT;

ALTER TABLE public.agent_product_candidates
  ADD CONSTRAINT agent_product_candidates_regular_price_nonnegative
    CHECK (regular_price IS NULL OR regular_price >= 0),
  ADD CONSTRAINT agent_product_candidates_deal_price_nonnegative
    CHECK (deal_price IS NULL OR deal_price >= 0);

-- ============================================================================
-- 202612060005_pin_draft_candidate_status.sql
-- ============================================================================

-- Allow the automated content pipeline to mark candidates after draft creation.
-- This is a workflow state only; it does not mean the product listing or affiliate route is verified.
ALTER TABLE public.agent_product_candidates
  DROP CONSTRAINT IF EXISTS agent_product_candidates_status_check;

ALTER TABLE public.agent_product_candidates
  ADD CONSTRAINT agent_product_candidates_status_check
  CHECK (status IN (
    'needs_listing_review',
    'researching',
    'verified',
    'rejected',
    'pin_drafts_created'
  ));

-- ============================================================================
-- 202612060006_agent_guide_drafts.sql
-- ============================================================================

-- Link autonomous topic candidates to private, human-reviewable JRC guide drafts.
ALTER TABLE public.articles
  ADD COLUMN IF NOT EXISTS agent_generated BOOLEAN NOT NULL DEFAULT FALSE,
  ADD COLUMN IF NOT EXISTS product_candidate_id UUID
    REFERENCES public.agent_product_candidates(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS opportunity_id UUID
    REFERENCES public.agent_opportunities(id) ON DELETE SET NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_articles_agent_candidate_unique
  ON public.articles(product_candidate_id)
  WHERE product_candidate_id IS NOT NULL AND agent_generated = TRUE;

CREATE INDEX IF NOT EXISTS idx_articles_agent_review
  ON public.articles(agent_generated, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_article
  ON public.pinterest_pins(article_id);

-- ============================================================================
-- 202612060007_agent_decision_feedback.sql
-- ============================================================================

-- Capture why JRC rejects research opportunities so decisions can be reviewed
-- weekly/monthly and used to improve future recommendations.
CREATE TABLE IF NOT EXISTS public.agent_decision_feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id UUID REFERENCES public.agent_opportunities(id) ON DELETE SET NULL,
  decision TEXT NOT NULL DEFAULT 'rejected'
    CHECK (decision IN ('rejected','approved')),
  reason_category TEXT NOT NULL,
  reason_notes TEXT,
  opportunity_title_snapshot TEXT NOT NULL,
  niche_snapshot TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  reviewed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_agent_decision_feedback_created
  ON public.agent_decision_feedback(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_decision_feedback_reviewed
  ON public.agent_decision_feedback(reviewed_at, created_at DESC);

ALTER TABLE public.agent_decision_feedback ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Admins manage agent decision feedback" ON public.agent_decision_feedback;
CREATE POLICY "Admins manage agent decision feedback"
  ON public.agent_decision_feedback FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

GRANT SELECT, INSERT, UPDATE, DELETE ON public.agent_decision_feedback TO authenticated;

-- ============================================================================
-- 202612060008_pin_decision_feedback.sql
-- ============================================================================

-- Add durable Pin-level rejection feedback and an explicit rejected state.
ALTER TABLE public.agent_decision_feedback
  ADD COLUMN IF NOT EXISTS pin_id UUID REFERENCES public.pinterest_pins(id) ON DELETE SET NULL;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_status_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_status_check
  CHECK (status IN ('draft', 'ready', 'scheduled', 'published', 'archived', 'rejected'));

CREATE INDEX IF NOT EXISTS idx_agent_decision_feedback_pin
  ON public.agent_decision_feedback(pin_id, created_at DESC)
  WHERE pin_id IS NOT NULL;

-- ============================================================================
-- 202612060009_pinterest_publish_queue.sql
-- ============================================================================

-- Approval-controlled Pinterest publishing.
-- This migration is intentionally one-time and transactional at the database level.

ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS pinterest_board_id TEXT,
  ADD COLUMN IF NOT EXISTS pinterest_pin_id TEXT,
  ADD COLUMN IF NOT EXISTS publish_attempted_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS publish_error TEXT,
  ADD COLUMN IF NOT EXISTS publish_environment TEXT,
  ADD COLUMN IF NOT EXISTS publish_access_tier TEXT NOT NULL DEFAULT 'trial',
  ADD COLUMN IF NOT EXISTS pinterest_url TEXT,
  ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_status_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_status_check
  CHECK (status IN (
    'draft', 'ready', 'queued', 'publishing', 'publish_failed',
    'publish_unknown', 'scheduled', 'published', 'archived', 'rejected'
  ));

CREATE INDEX IF NOT EXISTS idx_agent_tasks_pin_publish_queue
  ON public.agent_tasks(status, created_at)
  WHERE task_type = 'pin_publish';

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_publish_status
  ON public.pinterest_pins(status, created_at DESC)
  WHERE status IN ('queued', 'publishing', 'publish_failed', 'publish_unknown');

CREATE OR REPLACE FUNCTION public.admin_queue_pin_publish(
  p_pin_id UUID,
  p_title TEXT,
  p_description TEXT,
  p_image_url TEXT,
  p_destination_url TEXT,
  p_board_name TEXT,
  p_public_base TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
  v_article RECORD;
  v_task_id UUID;
  v_expected_destination TEXT;
  v_board_name TEXT;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to approve and publish Pins';
  END IF;

  v_board_name := btrim(regexp_replace(coalesce(p_board_name, ''), '[[:space:]]+', ' ', 'g'));
  IF v_board_name = '' OR length(v_board_name) > 50 THEN
    RAISE EXCEPTION 'A topic-matched Pinterest board name of 1–50 characters is required';
  END IF;
  IF p_title IS NULL OR btrim(p_title) = '' OR length(btrim(p_title)) > 100 THEN
    RAISE EXCEPTION 'Pin title must contain 1–100 characters';
  END IF;
  IF p_description IS NULL OR length(p_description) > 800 THEN
    RAISE EXCEPTION 'Pin description must be 800 characters or fewer';
  END IF;
  IF p_image_url IS NULL OR p_image_url !~* '^https://[^[:space:]]+$' THEN
    RAISE EXCEPTION 'Pin image must be an absolute HTTPS URL';
  END IF;
  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;

  IF v_pin.pin_type = 'informational' THEN
    IF NULLIF(btrim(p_destination_url), '') IS NOT NULL
       AND p_destination_url !~* '^https://[^[:space:]]+$' THEN
      RAISE EXCEPTION 'Optional Pin destination must be an absolute HTTPS URL when supplied';
    END IF;
  ELSE
    IF p_destination_url IS NULL OR p_destination_url !~* '^https://[^[:space:]]+$' THEN
      RAISE EXCEPTION 'Commercial Pin destination must be an absolute HTTPS URL';
    END IF;
  END IF;

  IF v_pin.status = 'queued' THEN
    SELECT id INTO v_task_id
    FROM public.agent_tasks
    WHERE task_type = 'pin_publish'
      AND input->>'pin_id' = p_pin_id::TEXT
      AND status IN ('pending', 'in_progress')
    ORDER BY created_at DESC
    LIMIT 1;
    IF v_task_id IS NOT NULL THEN
      RETURN jsonb_build_object(
        'status', 'queued',
        'task_id', v_task_id,
        'board_name', v_pin.board_name,
        'already_queued', TRUE
      );
    END IF;
    RAISE EXCEPTION 'Pin is queued but has no active publishing task; inspect the worker queue before retrying';
  END IF;

  IF v_pin.status NOT IN ('draft', 'ready', 'publish_failed') THEN
    RAISE EXCEPTION 'Pin cannot be queued from status %', v_pin.status;
  END IF;

  IF v_pin.article_id IS NOT NULL THEN
    SELECT status, slug INTO v_article
    FROM public.articles
    WHERE id = v_pin.article_id;
    IF NOT FOUND OR v_article.status <> 'published' THEN
      RAISE EXCEPTION 'The linked JRC guide must be published before its Pin can be queued';
    END IF;
    IF p_public_base IS NULL OR btrim(p_public_base) = '' THEN
      RAISE EXCEPTION 'The public JRC site URL is required for guide-linked Pins';
    END IF;
    v_expected_destination := rtrim(btrim(p_public_base), '/') || '/guides/' || v_article.slug;
    IF p_destination_url IS NULL OR p_destination_url <> v_expected_destination THEN
      RAISE EXCEPTION 'Pin destination must exactly match the published JRC guide URL';
    END IF;
  END IF;

  UPDATE public.pinterest_pins
  SET title = btrim(p_title),
      description = btrim(p_description),
      image_url = btrim(p_image_url),
      destination_url = NULLIF(btrim(p_destination_url), ''),
      board_name = v_board_name,
      status = 'queued',
      publish_error = NULL,
      publish_attempted_at = NULL
  WHERE id = p_pin_id;

  INSERT INTO public.agent_tasks (
    task_type, status, input, requested_by, approved_by, approved_at
  ) VALUES (
    'pin_publish', 'pending',
    jsonb_build_object('pin_id', p_pin_id, 'requested_from', 'admin_pin_approval'),
    auth.uid(), auth.uid(), NOW()
  )
  RETURNING id INTO v_task_id;

  RETURN jsonb_build_object(
    'status', 'queued',
    'task_id', v_task_id,
    'board_name', v_board_name,
    'already_queued', FALSE
  );
END;
$$;

REVOKE ALL ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) TO authenticated;

CREATE OR REPLACE FUNCTION public.admin_resolve_pin_publish_unknown(
  p_pin_id UUID,
  p_pin_exists BOOLEAN,
  p_pinterest_pin_id TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to reconcile a Pinterest publishing result';
  END IF;

  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;
  IF v_pin.status <> 'publish_unknown' THEN
    RAISE EXCEPTION 'Only Pins with an unknown publishing result can be reconciled';
  END IF;
  IF p_pin_exists IS NULL THEN
    RAISE EXCEPTION 'Confirm whether the Pin exists in Pinterest before reconciling';
  END IF;

  IF p_pin_exists THEN
    IF p_pinterest_pin_id IS NULL OR p_pinterest_pin_id !~ '^[0-9]+$' THEN
      RAISE EXCEPTION 'Enter the numeric Pinterest Pin ID that you verified in your account';
    END IF;
    UPDATE public.pinterest_pins
    SET status = 'published',
        pinterest_pin_id = p_pinterest_pin_id,
        pinterest_url = 'https://www.pinterest.com/pin/' || p_pinterest_pin_id || '/',
        published_at = COALESCE(published_at, NOW()),
        publish_error = NULL
    WHERE id = p_pin_id;
    RETURN jsonb_build_object('status', 'published', 'pinterest_pin_id', p_pinterest_pin_id);
  END IF;

  UPDATE public.pinterest_pins
  SET status = 'publish_failed',
      publish_error = 'Admin checked Pinterest and confirmed no Pin exists. Manual retry is permitted.'
  WHERE id = p_pin_id;
  RETURN jsonb_build_object('status', 'publish_failed', 'retry_allowed', TRUE);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) TO authenticated;

-- ============================================================================
-- 202612060010_pinterest_pin_analytics.sql
-- ============================================================================

-- Daily snapshots of organic Pinterest Pin performance.
CREATE TABLE IF NOT EXISTS public.pinterest_pin_analytics (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pin_id UUID NOT NULL REFERENCES public.pinterest_pins(id) ON DELETE CASCADE,
  pinterest_pin_id TEXT NOT NULL,
  period_start DATE NOT NULL,
  period_end DATE NOT NULL,
  metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT pinterest_pin_analytics_period_unique UNIQUE (pin_id, period_start, period_end),
  CONSTRAINT pinterest_pin_analytics_period_valid CHECK (period_end >= period_start)
);

CREATE INDEX IF NOT EXISTS idx_pinterest_pin_analytics_pin_period
  ON public.pinterest_pin_analytics(pin_id, period_end DESC);

ALTER TABLE public.pinterest_pin_analytics ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Admins read Pinterest Pin analytics" ON public.pinterest_pin_analytics;
CREATE POLICY "Admins read Pinterest Pin analytics"
  ON public.pinterest_pin_analytics FOR SELECT TO authenticated
  USING (public.is_admin());

GRANT SELECT ON public.pinterest_pin_analytics TO authenticated;

-- ============================================================================
-- 202612060011_manual_pin_uploads.sql
-- ============================================================================

-- Record manual Pinterest uploads separately from API-published Pins.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS manual_published_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS manual_pinterest_url TEXT;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_status_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_status_check
  CHECK (status IN (
    'draft', 'ready', 'queued', 'publishing', 'publish_failed',
    'publish_unknown', 'scheduled', 'published', 'manual_published',
    'archived', 'rejected'
  ));

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_manual_published
  ON public.pinterest_pins(manual_published_at DESC)
  WHERE status = 'manual_published';

-- ============================================================================
-- 202612060012_daily_pin_plan.sql
-- ============================================================================

-- Daily content planning metadata. Planning does not approve or publish Pins.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS planned_publish_date DATE,
  ADD COLUMN IF NOT EXISTS daily_slot TEXT,
  ADD COLUMN IF NOT EXISTS daily_slot_position INTEGER;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_daily_slot_check;
ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_daily_slot_check
  CHECK (
    (daily_slot IS NULL AND daily_slot_position IS NULL)
    OR (
      daily_slot IN ('commercial', 'informational')
      AND daily_slot_position BETWEEN 1 AND 5
      AND (daily_slot = 'commercial' OR daily_slot_position <= 3)
    )
  );

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_daily_plan
  ON public.pinterest_pins(planned_publish_date, daily_slot, daily_slot_position)
  WHERE planned_publish_date IS NOT NULL;


-- ============================================================================
-- 202612160001_manual_upload_copy_tracking.sql
-- ============================================================================

-- Track manual copy handoff separately from an actual Pinterest upload.
-- A copied package leaves the ready-to-copy queue but remains visible until uploaded.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS manual_upload_copied_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_manual_upload_copied
  ON public.pinterest_pins(manual_upload_copied_at DESC)
  WHERE status = 'ready' AND manual_upload_copied_at IS NOT NULL;


-- ============================================================================
-- 202612190001_expand_informational_pin_capacity.sql
-- ============================================================================

-- Expand the daily informational Pin plan to support broader market coverage.
-- This does not publish Pins or change Pinterest account API access.
ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_daily_slot_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_daily_slot_check
  CHECK (
    (daily_slot IS NULL AND daily_slot_position IS NULL)
    OR (
      daily_slot = 'commercial'
      AND daily_slot_position BETWEEN 1 AND 5
    )
    OR (
      daily_slot = 'informational'
      AND daily_slot_position BETWEEN 1 AND 10
    )
  );

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_info_daily_capacity
  ON public.pinterest_pins(created_at, board_name)
  WHERE agent_generated = TRUE AND pin_type = 'informational';


-- ============================================================================
-- 202612190002_agent_board_registry.sql
-- ============================================================================

-- Dynamic JRC Finds board registry and per-board publishing targets.
CREATE TABLE IF NOT EXISTS public.agent_board_settings (
  board_name TEXT PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  daily_target INTEGER NOT NULL DEFAULT 2 CHECK (daily_target BETWEEN 0 AND 10),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.agent_board_settings (board_name, slug, description, daily_target)
VALUES
  ('Construction Gear That Works', 'construction-gear-that-works',
   'Practical construction gear, workwear, and tools selected for real work conditions.', 2),
  ('Small Space Home Organization', 'small-space-home-organization',
   'Space-saving storage, compact organizers, and practical small-home solutions.', 2),
  ('Affordable Home Upgrades & Decor', 'affordable-home-upgrades-decor',
   'Budget-friendly home improvements, renter-friendly upgrades, and affordable decor.', 2)
ON CONFLICT (board_name) DO NOTHING;

WITH source_boards AS (
  SELECT DISTINCT
    btrim(p.board_name) AS board_name,
    trim(both '-' from regexp_replace(lower(btrim(p.board_name)), '[^a-z0-9]+', '-', 'g')) AS base_slug
  FROM public.pinterest_pins p
  WHERE NULLIF(btrim(p.board_name), '') IS NOT NULL
),
ranked_boards AS (
  SELECT
    board_name,
    base_slug,
    row_number() OVER (PARTITION BY base_slug ORDER BY board_name) AS slug_rank
  FROM source_boards
  WHERE base_slug <> ''
)
INSERT INTO public.agent_board_settings (board_name, slug, description, daily_target)
SELECT
  board_name,
  CASE
    WHEN slug_rank = 1
      AND NOT EXISTS (
        SELECT 1 FROM public.agent_board_settings existing
        WHERE existing.slug = ranked_boards.base_slug
      )
    THEN base_slug
    ELSE base_slug || '-' || substr(md5(board_name), 1, 6)
  END,
  'Useful finds and practical comparisons for ' || board_name || '.',
  2
FROM ranked_boards
ON CONFLICT (board_name) DO NOTHING;

ALTER TABLE public.agent_board_settings ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Public can read active JRC boards" ON public.agent_board_settings;
CREATE POLICY "Public can read active JRC boards"
  ON public.agent_board_settings FOR SELECT TO anon, authenticated
  USING (is_active OR public.is_admin());

DROP POLICY IF EXISTS "Admins manage JRC board settings" ON public.agent_board_settings;
CREATE POLICY "Admins manage JRC board settings"
  ON public.agent_board_settings FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

GRANT SELECT ON public.agent_board_settings TO anon, authenticated;
GRANT INSERT, UPDATE, DELETE ON public.agent_board_settings TO authenticated;

-- Public pages may display only Pins that have actually been published.
DROP POLICY IF EXISTS "Public can read published JRC Pins" ON public.pinterest_pins;
CREATE POLICY "Public can read published JRC Pins"
  ON public.pinterest_pins FOR SELECT TO anon, authenticated
  USING (status IN ('published', 'manual_published'));

GRANT SELECT ON public.pinterest_pins TO anon, authenticated;

CREATE INDEX IF NOT EXISTS idx_agent_board_settings_active_name
  ON public.agent_board_settings(is_active, board_name);
CREATE INDEX IF NOT EXISTS idx_pinterest_pins_public_board
  ON public.pinterest_pins(board_name, published_at DESC)
  WHERE status IN ('published', 'manual_published');


-- ============================================================================
-- 202612190003_affiliate_link_staging.sql
-- ============================================================================

-- Affiliate destinations are a separate final-stage asset from verified product listings.
-- No affiliate URL is populated or used until JRC has program approval and a verified link.
ALTER TABLE public.agent_product_candidates
  ADD COLUMN IF NOT EXISTS affiliate_url TEXT,
  ADD COLUMN IF NOT EXISTS affiliate_link_verified_at TIMESTAMPTZ;

COMMENT ON COLUMN public.agent_product_candidates.affiliate_url IS
  'Verified Associates destination; must remain NULL until the affiliate integration is authorized.';
COMMENT ON COLUMN public.agent_product_candidates.affiliate_link_verified_at IS
  'Timestamp when the affiliate destination was verified against the approved program.';


-- ============================================================================
-- 202612190004_enable_jrc_finds_realtime.sql
-- ============================================================================

-- Keep JRC Finds public pages and admin queues synchronized with database changes.
-- This removes the need for a frontend deployment when boards or published Pins change.
-- Skip tables that are not present in older installations; later migrations can add them.
DO $$
DECLARE
  table_name text;
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    FOREACH table_name IN ARRAY ARRAY[
      'agent_board_settings',
      'pinterest_pins',
      'agent_opportunities',
      'agent_research_runs',
      'agent_research_items',
      'agent_decision_feedback'
    ]
    LOOP
      IF to_regclass('public.' || table_name) IS NOT NULL
         AND NOT EXISTS (
           SELECT 1 FROM pg_publication_tables
           WHERE pubname = 'supabase_realtime'
             AND schemaname = 'public'
             AND tablename = table_name
         ) THEN
        EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I', table_name);
      END IF;
    END LOOP;
  END IF;
END $$;
