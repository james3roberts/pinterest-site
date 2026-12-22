-- Expand the daily informational Pin plan to support broader market coverage.
-- This does not publish Pins or change Pinterest account API access.
ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_daily_slot_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_daily_slot_check
  CHECK (
    (daily_slot IS NULL AND daily_slot_position IS NULL)
    OR (
      daily_slot = 'commercial'
      AND daily_slot_position BETWEEN 1 AND 5
    )
    OR (
      daily_slot = 'informational'
      AND daily_slot_position BETWEEN 1 AND 10
    )
  );

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_info_daily_capacity
  ON public.pinterest_pins(created_at, board_name)
  WHERE agent_generated = TRUE AND pin_type = 'informational';
