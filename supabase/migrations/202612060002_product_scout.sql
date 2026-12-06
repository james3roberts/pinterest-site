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
