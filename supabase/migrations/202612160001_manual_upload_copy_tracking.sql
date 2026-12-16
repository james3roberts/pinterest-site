-- Track manual copy handoff separately from an actual Pinterest upload.
-- A copied package leaves the ready-to-copy queue but remains visible until uploaded.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS manual_upload_copied_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_manual_upload_copied
  ON public.pinterest_pins(manual_upload_copied_at DESC)
  WHERE status = 'ready' AND manual_upload_copied_at IS NOT NULL;
