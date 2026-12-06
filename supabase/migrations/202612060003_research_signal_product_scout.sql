-- Link exploratory product candidates back to the raw research signal that inspired them.
-- Existing opportunity-based Product Scout records remain unchanged.
ALTER TABLE public.agent_product_candidates
  ADD COLUMN IF NOT EXISTS research_item_id UUID
    REFERENCES public.agent_research_items(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_agent_product_candidates_research_item
  ON public.agent_product_candidates(research_item_id);
