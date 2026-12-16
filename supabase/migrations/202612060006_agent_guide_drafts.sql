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
