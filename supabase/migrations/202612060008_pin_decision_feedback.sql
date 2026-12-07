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
