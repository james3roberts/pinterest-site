-- Keep JRC Finds public pages and admin queues synchronized with database changes.
-- This removes the need for a frontend deployment when boards or published Pins change.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'agent_board_settings'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.agent_board_settings;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'pinterest_pins'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.pinterest_pins;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'agent_opportunities'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.agent_opportunities;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'agent_research_runs'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.agent_research_runs;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'agent_research_items'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.agent_research_items;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'agent_decision_feedback'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.agent_decision_feedback;
    END IF;
  END IF;
END $$;
