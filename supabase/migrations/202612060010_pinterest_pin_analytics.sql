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
