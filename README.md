# JRC Gear Guide

Practical gear comparisons and buying guides, with a private admin area
for managing content. The long-term goal is an affiliate site driven by
Pinterest traffic, with AI-assisted research and drafting where a human
approves everything before it is published.

## Tech

- React 19 + Vite
- Tailwind CSS 3
- React Router
- Supabase (auth, Postgres database, row-level security)
- Tiptap (rich-text article editor)

## Running locally

```bash
npm install
npm run dev
```

Create a `.env.local` file in the project root (it is git-ignored) with
the values from your Supabase project settings:

```
VITE_SUPABASE_URL=...
VITE_SUPABASE_PUBLISHABLE_KEY=...
# Set after choosing the canonical public domain; required for automatic Pin destination linking.
VITE_PUBLIC_SITE_URL=https://your-final-domain.example
```

Other scripts: `npm run build`, `npm run preview`, `npm run lint`.

## Database

The schema lives in `supabase/migrations/`. Every table has row-level
security enabled. Admin access is granted by adding a user to the
`admin_users` table.

## Project layout

```
src/
  components/     shared components (ProtectedRoute, Admin/RichTextEditor)
  context/        AuthContext (Supabase session and admin role)
  lib/            Supabase client
  pages/Admin/    Login, Dashboard, Articles
  App.jsx         routes and the public homepage
supabase/
  migrations/     database schema
```

## Roadmap

1. Finish the website: public article pages, publish flow, legal pages
2. Content model and approval queue in the admin area
3. AI-assisted content drafting (human approval required)
4. Publishing to the site and Pinterest
5. Analytics and performance tracking

## TODO

- Choose the final domain, then add the sitemap and update robots.txt
- Add a logo and favicon


## Pinterest Trends API (Trial access required)

The local worker includes a connector for Pinterest's documented v5 trending-keywords endpoint. It stores raw keyword trends and growth/time-series metrics for later commercial-intent scoring. It does not scrape Pinterest or publish content.

After Pinterest grants API access and a test/access token is available, add it only to `agent/.env` on the Ubuntu computer:

```dotenv
PINTEREST_ACCESS_TOKEN=your_private_token_here
```

Never commit the real token, place it in the browser, or paste it into chat. The dashboard's **Queue Pinterest Trends API scan** action submits a job to the local worker. Until access is approved and the token is configured, leave that action unused.

The current documented Trends API returns up to 50 trending keywords for today's results, with growth percentages and relative-interest time series. It does not establish product sales, outbound clicks, or purchases. Shopping Trends UI metrics and any additional API endpoints must be verified separately before being treated as available data.
