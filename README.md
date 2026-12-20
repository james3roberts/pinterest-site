# JRC Finds

JRC Finds is a broad consumer-product market discovery and Pinterest publishing workspace. It is not a blog or an editorial publishing site.

The system is designed to:
- Discover emerging and established product markets across a wide range of ordinary consumer categories.
- Monitor signals over time and distinguish rising, stable, mixed, and declining interest when historical evidence exists.
- Keep source evidence and uncertainty visible instead of treating a trend as proof of sales.
- Recommend and organize Pinterest boards around meaningful markets and submarkets.
- Prepare original, market-specific Pinterest graphics and Pin copy.
- Manage review, rejection feedback, manual publishing, and performance history.

**Current publishing sequence:** prepare and quality-check original Pin artwork and copy first. Product photos and destination links are deliberately deferred until the final authorized affiliate-program integration stage. Do not insert retailer images, affiliate links, or unsupported product claims into pre-approval Pins.

## Tech

- React 19 + Vite
- Tailwind CSS 3
- React Router
- Supabase (auth, Postgres database, row-level security, image storage)
- Python research and publishing worker
- Pinterest API integration where the account's access level permits

## Running locally

```bash
npm install
npm run dev
```

Create a git-ignored `.env.local` file with the values from the Supabase project settings:

```dotenv
VITE_SUPABASE_URL=...
VITE_SUPABASE_PUBLISHABLE_KEY=...
```

The worker uses its own `agent/.env` file for server-side credentials. Never put Supabase service-role keys, Pinterest access tokens, or other secrets in frontend environment variables or commit them to Git.

Other scripts: `npm run build`, `npm run preview`, `npm run lint`.

## Main workflow

1. Run broad market research.
2. Review source evidence and trend direction.
3. Approve worthwhile markets and create or reuse appropriate boards.
4. Generate original Pins without product photos or affiliate destinations.
5. Review, edit, approve, reject, and manually publish Pins.
6. Record the Pinterest Pin URL and performance signals when available.
7. Add authorized product photos and affiliate destinations only after program approval and compliance checks.

## Project layout

```
agent/             Python research worker, scoring, graphics, publishing
src/components/    Shared layout and protected admin components
src/lib/            Supabase, board strategy, Pin approval and analytics helpers
src/pages/          Public JRC Finds landing page and admin workspace
supabase/migrations/ Database schema and policy changes
```

## Deployment discipline

Keep development on a non-production branch while the current hosting usage allowance is constrained. Avoid production deploys for content updates: Pin records, board records, review decisions, and publishing status should be served from Supabase so they can update without rebuilding the frontend. Only deploy when application code changes have passed tests and are ready for release.

## Safety and compliance

- Trend and autocomplete data are discovery clues, not search-volume measurements or proof of purchase intent.
- Preserve source attribution, timestamps, and the limits of each data source.
- Never claim a product is available, popular, or best-selling without suitable evidence.
- Use product imagery only when the relevant program and image-use terms authorize it.
- Display required affiliate disclosures before affiliate links are used.
- Commercial Pin destinations remain disabled unless both `JRC_AMAZON_ASSOCIATES_APPROVED=true` and `JRC_AFFILIATE_INTEGRATION_ENABLED=true` are explicitly set, and the candidate has a verified ASIN, eligible affiliate status, and a verified Amazon tracking URL.
- Respect Pinterest API access tiers and Amazon Associates / Creators API requirements.

## JRC Finds board registry

The public site is a product-discovery destination, not a blog. Public board pages are generated from `agent_board_settings` and published Pin records. The admin **Boards & Daily Targets** screen manages each board's daily informational Pin target (0–10). New approved markets can create board records automatically.

Apply the migrations in timestamp order. The consolidated `supabase/setup_all.sql` includes the current agent migrations through `202612190004_enable_jrc_finds_realtime.sql`. If applying migrations individually, use every file in `supabase/migrations/` in timestamp order; do not also run the consolidated setup file.

The worker creates informational Pins with original artwork only. Product photography, retailer destinations, and affiliate links remain disabled in the current production path and are added only during the final authorized affiliate-integration stage.
