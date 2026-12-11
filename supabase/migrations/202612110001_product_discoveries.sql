-- Authorized product discovery records. eBay data is research evidence only.
CREATE TABLE IF NOT EXISTS public.agent_product_discoveries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id UUID REFERENCES public.agent_opportunities(id) ON DELETE CASCADE,
  research_item_id UUID REFERENCES public.agent_research_items(id) ON DELETE SET NULL,
  task_id UUID REFERENCES public.agent_tasks(id) ON DELETE SET NULL,
  provider TEXT NOT NULL,
  provider_item_id TEXT NOT NULL,
  product_title TEXT NOT NULL,
  brand TEXT,
  item_url TEXT NOT NULL,
  marketplace TEXT NOT NULL DEFAULT 'EBAY_US',
  price NUMERIC(10,2),
  currency TEXT,
  condition TEXT,
  seller_username TEXT,
  seller_feedback_percentage NUMERIC(6,2),
  seller_feedback_score INTEGER,
  discovery_score NUMERIC(5,2) NOT NULL DEFAULT 0,
  provider_data JSONB NOT NULL DEFAULT '{}'::jsonb,
  discovered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(provider, provider_item_id)
);
CREATE INDEX IF NOT EXISTS idx_agent_product_discoveries_opportunity
  ON public.agent_product_discoveries(opportunity_id, discovery_score DESC);
ALTER TABLE public.agent_product_discoveries ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Admins manage agent product discoveries" ON public.agent_product_discoveries;
CREATE POLICY "Admins manage agent product discoveries"
  ON public.agent_product_discoveries FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());
GRANT SELECT, INSERT, UPDATE, DELETE ON public.agent_product_discoveries TO authenticated;
