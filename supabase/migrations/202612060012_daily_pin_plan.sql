-- Daily content planning metadata. Planning does not approve or publish Pins.
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS planned_publish_date DATE,
  ADD COLUMN IF NOT EXISTS daily_slot TEXT,
  ADD COLUMN IF NOT EXISTS daily_slot_position INTEGER;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_daily_slot_check;
ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_daily_slot_check
  CHECK (
    (daily_slot IS NULL AND daily_slot_position IS NULL)
    OR (
      daily_slot IN ('commercial', 'informational')
      AND daily_slot_position BETWEEN 1 AND 5
      AND (daily_slot = 'commercial' OR daily_slot_position <= 3)
    )
  );

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_daily_plan
  ON public.pinterest_pins(planned_publish_date, daily_slot, daily_slot_position)
  WHERE planned_publish_date IS NOT NULL;
