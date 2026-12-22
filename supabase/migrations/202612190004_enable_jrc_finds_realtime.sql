-- Keep JRC Finds public pages and admin queues synchronized with database changes.
-- This removes the need for a frontend deployment when boards or published Pins change.
-- Skip tables that are not present in older installations; later migrations can add them.
DO $$
DECLARE
  table_name text;
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    FOREACH table_name IN ARRAY ARRAY[
      'agent_board_settings',
      'pinterest_pins',
      'agent_opportunities',
      'agent_research_runs',
      'agent_research_items',
      'agent_decision_feedback'
    ]
    LOOP
      IF to_regclass('public.' || table_name) IS NOT NULL
         AND NOT EXISTS (
           SELECT 1 FROM pg_publication_tables
           WHERE pubname = 'supabase_realtime'
             AND schemaname = 'public'
             AND tablename = table_name
         ) THEN
        EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I', table_name);
      END IF;
    END LOOP;
  END IF;
END $$;
