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
