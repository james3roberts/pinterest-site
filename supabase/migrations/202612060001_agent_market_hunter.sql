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
