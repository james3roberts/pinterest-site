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
