-- Record manual Pinterest uploads separately from API-published Pins.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS manual_published_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS manual_pinterest_url TEXT;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_status_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_status_check
  CHECK (status IN (
    'draft', 'ready', 'queued', 'publishing', 'publish_failed',
    'publish_unknown', 'scheduled', 'published', 'manual_published',
    'archived', 'rejected'
  ));

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_manual_published
  ON public.pinterest_pins(manual_published_at DESC)
  WHERE status = 'manual_published';
