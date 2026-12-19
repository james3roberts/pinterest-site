-- Affiliate destinations are a separate final-stage asset from verified product listings.
-- No affiliate URL is populated or used until JRC has program approval and a verified link.
ALTER TABLE public.agent_product_candidates
  ADD COLUMN IF NOT EXISTS affiliate_url TEXT,
  ADD COLUMN IF NOT EXISTS affiliate_link_verified_at TIMESTAMPTZ;

COMMENT ON COLUMN public.agent_product_candidates.affiliate_url IS
  'Verified Associates destination; must remain NULL until the affiliate integration is authorized.';
COMMENT ON COLUMN public.agent_product_candidates.affiliate_link_verified_at IS
  'Timestamp when the affiliate destination was verified against the approved program.';
