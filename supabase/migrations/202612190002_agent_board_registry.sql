-- Dynamic JRC Finds board registry and per-board publishing targets.
CREATE TABLE IF NOT EXISTS public.agent_board_settings (
  board_name TEXT PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  daily_target INTEGER NOT NULL DEFAULT 2 CHECK (daily_target BETWEEN 0 AND 10),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.agent_board_settings (board_name, slug, description, daily_target)
VALUES
  ('Construction Gear That Works', 'construction-gear-that-works',
   'Practical construction gear, workwear, and tools selected for real work conditions.', 2),
  ('Small Space Home Organization', 'small-space-home-organization',
   'Space-saving storage, compact organizers, and practical small-home solutions.', 2),
  ('Affordable Home Upgrades & Decor', 'affordable-home-upgrades-decor',
   'Budget-friendly home improvements, renter-friendly upgrades, and affordable decor.', 2)
ON CONFLICT (board_name) DO NOTHING;

WITH source_boards AS (
  SELECT DISTINCT
    btrim(p.board_name) AS board_name,
    trim(both '-' from regexp_replace(lower(btrim(p.board_name)), '[^a-z0-9]+', '-', 'g')) AS base_slug
  FROM public.pinterest_pins p
  WHERE NULLIF(btrim(p.board_name), '') IS NOT NULL
),
ranked_boards AS (
  SELECT
    board_name,
    base_slug,
    row_number() OVER (PARTITION BY base_slug ORDER BY board_name) AS slug_rank
  FROM source_boards
  WHERE base_slug <> ''
)
INSERT INTO public.agent_board_settings (board_name, slug, description, daily_target)
SELECT
  board_name,
  CASE
    WHEN slug_rank = 1
      AND NOT EXISTS (
        SELECT 1 FROM public.agent_board_settings existing
        WHERE existing.slug = ranked_boards.base_slug
      )
    THEN base_slug
    ELSE base_slug || '-' || substr(md5(board_name), 1, 6)
  END,
  'Useful finds and practical comparisons for ' || board_name || '.',
  2
FROM ranked_boards
ON CONFLICT (board_name) DO NOTHING;

ALTER TABLE public.agent_board_settings ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Public can read active JRC boards" ON public.agent_board_settings;
CREATE POLICY "Public can read active JRC boards"
  ON public.agent_board_settings FOR SELECT TO anon, authenticated
  USING (is_active OR public.is_admin());

DROP POLICY IF EXISTS "Admins manage JRC board settings" ON public.agent_board_settings;
CREATE POLICY "Admins manage JRC board settings"
  ON public.agent_board_settings FOR ALL TO authenticated
  USING (public.is_admin()) WITH CHECK (public.is_admin());

GRANT SELECT ON public.agent_board_settings TO anon, authenticated;
GRANT INSERT, UPDATE, DELETE ON public.agent_board_settings TO authenticated;

-- Public pages may display only Pins that have actually been published.
DROP POLICY IF EXISTS "Public can read published JRC Pins" ON public.pinterest_pins;
CREATE POLICY "Public can read published JRC Pins"
  ON public.pinterest_pins FOR SELECT TO anon, authenticated
  USING (status IN ('published', 'manual_published'));

GRANT SELECT ON public.pinterest_pins TO anon, authenticated;

CREATE INDEX IF NOT EXISTS idx_agent_board_settings_active_name
  ON public.agent_board_settings(is_active, board_name);
CREATE INDEX IF NOT EXISTS idx_pinterest_pins_public_board
  ON public.pinterest_pins(board_name, published_at DESC)
  WHERE status IN ('published', 'manual_published');
