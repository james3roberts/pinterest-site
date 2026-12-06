# JRC Market Hunter — local worker v0.1

This first worker is deliberately free and uses Python's standard library only.

## What it does
- Polls the existing Supabase `agent_tasks` queue for `market_scan` tasks.
- Reads public Google Trends US RSS.
- Stores source headlines, URLs, evidence, timestamps, and transparent heuristic scores.
- Updates opportunity history rather than creating a duplicate for the same title.
- Records task and research-run status, including failures.
- Retries stale in-progress tasks after a restart.

## Setup
1. Apply `supabase/migrations/202612060001_agent_market_hunter.sql` in the Supabase SQL Editor.
2. Copy `.env.example` to `.env`.
3. Fill in `SUPABASE_URL` and the Supabase service-role key locally. The service-role key bypasses RLS: keep it only in this local file, never in React, Git, screenshots, or chat.
4. Run `python3 worker.py`.

No dependencies need installing. The worker is not yet a full product researcher or AI writer: v0.1 collects trend signals and scores keyword relevance. Scores are not sales probabilities. Future stages add niche classification, corroborating sources, local-model analysis, affiliate discovery, pin drafting, and approval/publishing integrations.
