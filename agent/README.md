# JRC Market Hunter and Product Scout — local worker

The local Python worker is free to run. It uses the Python standard library plus the open-source Pillow image library. Startup validates required Supabase configuration, retries stale-task recovery when the network is not ready, and then continues polling with systemd restart protection.

## Current capabilities
- Maintains a rolling 30-day Pin plan at five commercial and two informational Pins per day, assigning a date, slot type, and position without approving or publishing anything.
- Prioritizes explicitly approved Pin-publishing tasks as soon as valid Pinterest credentials are configured; publishing remains single-threaded and each Pin is confirmed before the next write.
- Polls Supabase for market scans, Pinterest Trends scans, product research, Pin-render tasks, and explicitly approved Pinterest publishing tasks; queues a free market scan automatically every 24 hours while the worker is online.
- Reads Google Trends US Trending Now RSS and Google autocomplete expansions from a broad seed set. Autocomplete is treated only as a query-discovery clue, never as search-volume or sales evidence; each source can fail independently.
- Retains all raw signals while applying a commercial-intent scorer with separate buyer-intent, product-fit, affiliate-fit, evidence-quality, and content-potential dimensions.
- Requires explicit shopping language plus a recognizable product/category before creating an opportunity; news, sports, and broadcast context is excluded from qualification.
- Leaves affiliate-fit at unknown/zero until a real affiliate route is verified; one Google Trends RSS feed is treated as weak evidence, not corroboration. Google autocomplete suggestions remain query-discovery clues and cannot independently trigger automatic product batches; unknown sources default to manual review.
- Stores opportunity history, source evidence, run metrics, and task logs.
- Builds the full manual Pin package (title, description, destination, canonical board assignment, and a hosted original graphic) independently of Pinterest API approval. Manual upload remains available while API publishing is unavailable.
- Pin graphic rendering is deliberately disabled by default until Jim visually approves the layout on a computer. Create a local-only sample with `.venv/bin/python agent/preview_pin.py`; it writes `agent/pin-preview.png` and does not upload anything. After the graphic is approved, set `JRC_PIN_RENDER_ENABLED=true` in the private `agent/.env` and restart the worker to begin rendering queued drafts.
- Automatically turns up to five newly qualified opportunities per scan into linked product-topic candidates, five original shopping/buying-guide Pin drafts plus two informational/save-worthy drafts by default (configurable with PIN_DRAFTS_PER_CANDIDATE and INFO_PIN_DRAFTS_PER_CANDIDATE), without requiring a JRC guide page or article draft. These are shopping-guide topics; the optional eBay adapter separately discovers individual listings without treating them as Amazon verification.
- Lets a user queue an imported Pinterest trend as an exploratory product-research lead without promoting it to a qualified opportunity; the candidate keeps a foreign-key link to its originating research signal.
- Recovers stale in-progress tasks after a restart.
- Assigns each Pin a consistent topic-matched public Pinterest board (for example, Gift Ideas for Women, Work Gear & Tools, or Pet Essentials). The Pin Review screen shows the assigned board and lets the admin change it from the canonical board list; that choice is saved with the Pin and copied into the manual upload package. At API publish time the worker reuses a matching public board or creates it if it does not exist. For manual uploads, create the named board in Pinterest once if it is not already present.
- Publishes only Pins explicitly approved by an admin through the dashboard, using the official Pinterest API v5. The queue operation is transactional; a queued Pin is published to its matched public board and the resulting Pinterest Pin/board IDs and URL are saved.
- Generates original 2:3 text-led Pin graphics locally with Pillow. It does not require retailer/manufacturer product photos or image permissions; the artwork is illustrative and does not pretend to depict the actual product.
- The dashboard separately records manually observed Amazon shopping signals ("bought in past month", Amazon's Choice, regular price, deal price, deal label, evidence URL, and observation time); these observations do not count as verified listing facts or unlock Pin generation.
- Uploads finished graphics to the project's Supabase Storage bucket and attaches them to the corresponding Pin drafts. Rendering is idempotent and can recover drafts whose image-render task needs retrying.
- Captures explicit rejection reasons for research opportunities and Pins, preserving a 30-day review history so JRC can improve recommendations from your feedback.
- Validates Pin copy, HTTPS media/destination URLs, and published JRC guide destinations before a Pin can be marked ready.

## Important Amazon boundary
The worker does **not** scrape Amazon pages or invent ratings, review counts, prices, delivery estimates, product-specific features, or affiliate eligibility. It creates general shopping-guide content and can discover individual eBay listings through the optional Browse API adapter. Amazon ASINs, Amazon listing facts, and affiliate destinations remain blank until supported by their own permitted source.

## Scoring tests

From the repository root, run the scoring regression tests with:

```bash
python3 -m unittest discover -s agent -p 'test_*.py' -v
```

The tests cover product-intent qualification, category-only false positives, sports/broadcast exclusions, gift intent, and the rule that affiliate fit remains unverified until checked.

## Setup
1. In Supabase SQL Editor, run the entire `supabase/setup_all.sql` file once. It contains migrations 001–012 in the correct order. This assumes the existing base schema migration `202611010001_initial_schema.sql` is already applied. Do not run the consolidated file and the twelve individual migrations both; the individual files remain the source-of-truth history.
2. From the repository root, copy `agent/.env.example` to `agent/.env`.
3. Fill in `SUPABASE_URL` and `SUPABASE_SECRET_KEY` locally using the `sb_secret_...` key from Supabase Project Settings → API Keys. The secret key bypasses RLS: keep it only in this local file, never in React, Git, screenshots, or chat. The worker also supports the legacy `SUPABASE_SERVICE_ROLE_KEY` variable if you still use a legacy JWT key.
4. Create and activate a virtual environment, then install the image-rendering dependency:
   - `python3 -m venv .venv`
   - `source .venv/bin/activate`
   - `python -m pip install -r agent/requirements.txt`
After Pinterest approves JRC's API app, register this local OAuth redirect URI in the Pinterest developer app: `http://localhost:8765/callback`. Then run `python3 agent/connect_pinterest.py` from the repository root. It defaults to the isolated Pinterest Sandbox (you can explicitly choose production), opens Pinterest authorization, requests the four board/Pin scopes, receives the callback locally, exchanges the code, and stores the environment, access token, refresh token, app credentials, and expiry in `agent/.env` with owner-only permissions. `PINTEREST_ACCESS_TIER` defaults to `trial`; keep it there until Pinterest explicitly approves Standard access. Do not set it to `standard` just because the API environment is `production`. The worker refreshes access tokens before expiry. Never paste these credentials into ChatGPT or commit the `.env` file. Test board matching and publishing in Sandbox first. Only switch to production after the integration passes and JRC has the appropriate Pinterest Standard access; Trial-created Pins and boards are visible only to the creator and will not receive public distribution.

5. From the repository root, run `.venv/bin/python agent/preflight.py`. This performs read-only checks of the required database columns and Storage bucket; it does not change data.
6. If preflight passes, start the worker with `.venv/bin/python agent/worker.py`, or install the systemd service as described below.

Optional worker settings in `.env`:
- `POLL_SECONDS` (default `45`; allowed range `5`–`3600`)
- `STARTUP_RECOVERY_ATTEMPTS` (default `5`; bounded to `1`–`10`)
- `AUTO_SCAN_INTERVAL_HOURS` (default `24`; minimum `1`)
- `STALE_TASK_MINUTES` (default `60`; minimum `5`)
- `PIN_DRAFTS_PER_CANDIDATE` (default `5`; maximum `5`)
- `INFO_PIN_DRAFTS_PER_CANDIDATE` (default `2`; maximum `3`)

The startup retry handles temporary connectivity delays during boot; it does not replace checking the Supabase schema, Storage permissions, or a live worker run after deployment.

## External data and affiliate access constraints

Checked December 2026:

- **Google Trends API:** Google's official API remains an alpha with access limited to selected testers. Until JRC is accepted, the worker uses the public Trending Now RSS feed; it does not have reliable programmatic access to arbitrary keyword history or related-query data. See https://developers.google.com/search/apis/trends
- **Amazon product data:** The Creators API requires final acceptance into Amazon Associates and at least 10 qualifying sales in the previous 30 days before API access. Until eligible, Amazon-specific data must be entered through manual listing review or another permitted source; eBay discovery remains separately labeled. See https://affiliate-program.amazon.com/creatorsapi/docs/
- **eBay product data:** The optional adapter uses the official Browse API keyword-search endpoint and application-token OAuth flow. Configure `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET` locally in `agent/.env`; use Production keys for live listings. The adapter requests a bounded set of fixed-price search results, normalizes listing metadata, ranks them using transparent listing-quality heuristics, and stores them separately from Amazon candidates. API credentials are cached in memory and never logged. See https://developer.ebay.com/develop/api/buy/browse_api and https://developer.ebay.com/api-docs/static/oauth-credentials.html.
- **eBay affiliate promotion:** EPN's current Network Agreement permits affiliate links on social sites that allow them, but lists promotion through generative-AI tools as a method requiring prior written approval. Because JRC uses an AI-assisted content workflow, do not promote eBay links until EPN confirms the workflow is approved. See https://partnernetwork.ebay.com/page/network-agreement

These constraints are why the research engine separates product discovery from affiliate verification and never treats a product search result as proof that JRC can monetize it.

## First foundation milestone: completion criteria

The research-to-draft foundation is considered ready for a controlled Ubuntu validation when all of the following are true:
- The ordered database migrations have been applied successfully.
- The worker starts with the local secret key and reaches Supabase without repeated connection errors.
- A queued market scan completes and records source/run metrics.
- A qualified topic produces one candidate, the configured Pin drafts, and original graphics. Guide-page creation is deferred.
- Re-queuing the same topic reuses its candidate, Pins, and guide rather than duplicating them.
- Listing verification, affiliate approval, and publishing remain separate human-controlled steps.

Automated CI uses mocked database responses; it proves application logic and frontend build, not live Supabase integration. Run `python3 preflight.py` on Ubuntu before starting the worker. It validates the required PostgREST schema and Storage bucket using read-only requests. A successful preflight does not upload a file or prove Storage write permission; the first controlled render task must confirm that separately.

## Current limitations / next build layers
- Discovery currently relies on Google Trends RSS plus Google autocomplete suggestions. These are free discovery clues, not proof of purchase demand or sales; Pinterest Trends API data is added only after Pinterest approves the app and the official token is configured.
- The worker produces five original, text-led shopping/buying-guide Pin drafts plus two informational/save-worthy drafts by default per newly qualified topic, without generating or requiring a guide page in the initial Pinterest launch. Configure the two batches independently with PIN_DRAFTS_PER_CANDIDATE (maximum five) and INFO_PIN_DRAFTS_PER_CANDIDATE (maximum three). These are draft-generation quantities per topic, not a daily publishing schedule. Drafts have no retailer destination until a permitted URL is verified; guide-page development is intentionally deferred until the Pinterest agent is running.
- The initial templates are a production foundation, not finished high-performing creative. Improve topic-specific copy, design variety, and source corroboration using measured Pin performance.
- Pinterest Trial access can create boards and Pins, but those creations are visible only to the creator as Sandbox entities—even if the API URL is the production host. Standard access is required for public audience distribution. The worker defaults new OAuth connections to the isolated Sandbox and records both API environment and access tier so the dashboard does not mislabel creator-only test Pins as public.
- A dashboard approval is the explicit authorization to publish that individual Pin. Approval atomically changes its state to queued and creates a worker task. The worker validates the destination, finds the exact matching public board or creates it, then creates the Pin and records the returned IDs and URL. Definite failures can be corrected and retried manually; ambiguous API outcomes are marked `publish_unknown` and are never automatically retried. JRC must first receive Pinterest API access and configure a token with `boards:read`, `boards:write`, `pins:read`, and `pins:write` scopes. No static board ID is required. Configure `PINTEREST_CLIENT_ID`, `PINTEREST_CLIENT_SECRET`, `PINTEREST_REFRESH_TOKEN`, and the initial `PINTEREST_ACCESS_TOKEN` locally. The worker refreshes the access token before expiry and atomically stores rotated tokens in the private local `.env` file (mode 0600); credentials are never printed. A bare access token without refresh credentials can expire and interrupt publishing.
- When an admin deliberately publishes a generated guide, the article manager fills in the linked Pins' empty destination URLs using `VITE_PUBLIC_SITE_URL` (or the current site origin). Existing destinations are preserved. The Pins still require individual review and approval.
- Next layers: validate live eBay product discovery after credentials and migration are configured, correlate product candidates with Amazon listings through a permitted source or manual review, source-backed product details through permitted APIs, automated daily Pin analytics snapshots (impressions, saves, Pin clicks, outbound clicks and rates), and live Sandbox verification followed by production enablement when Pinterest grants the required access tier.


## One-command Ubuntu update after migrations

After applying all required SQL migrations listed in the Setup section above (currently migrations 001–012) in Supabase, return to the repository on the `agent-foundation` branch and run:

```bash
bash agent/update-and-validate.sh
```

The script fast-forwards the branch, shows (but does not delete) local changes, runs the complete Python test suite, performs the read-only live Supabase preflight, then restarts or installs the user service and prints its recent logs. It stops before restarting the worker if tests or preflight fail. It does not apply SQL migrations or modify secrets.

## Run continuously on Ubuntu with systemd

The repository includes a user-level systemd service. It starts the worker in the background, restarts it after unexpected exits, and writes output to the system journal.

1. Stop any worker currently running in a terminal with `Ctrl+C` so there is only one worker.
2. From the repository root, pull the latest `agent-foundation` branch and run:
   ```bash
   bash agent/install-user-service.sh
   ```
3. Check it:
   ```bash
   systemctl --user status jrc-market-hunter.service
   journalctl --user -u jrc-market-hunter.service -n 50 --no-pager
   ```

The user service starts when the Ubuntu user session starts. To have it start at boot even before logging in, enable systemd lingering for your account (one-time system setting):
```bash
sudo loginctl enable-linger "$USER"
```
After enabling lingering, the service is managed by the user systemd manager across reboots. The computer must still be powered on, awake, and connected to the internet for scans to run. Tasks queued in Supabase remain pending while the worker is offline.

To manage it:
- `systemctl --user restart jrc-market-hunter.service`
- `systemctl --user stop jrc-market-hunter.service`
- `systemctl --user disable --now jrc-market-hunter.service`
- `journalctl --user -u jrc-market-hunter.service -f`

The service reads the existing local `agent/.env`; it does not copy or expose secrets.


### Product listing and affiliate evidence guardrails
- Product listing URLs are parsed for a real Amazon ASIN; generic search URLs and non-Amazon hosts cannot be recorded as exact listing evidence.
- When a candidate already has an ASIN, manually entered listing evidence must match it.
- Product listing verification is separate from affiliate approval.
- The Product Scout UI cannot manually set affiliate status to eligible. Eligibility must come from a separately documented approved affiliate program/campaign before an affiliate destination is attached.
- Frontend evidence helpers have Node built-in unit tests, run by CI before the Vite build.


## Manual Pinterest upload mode

Until public API access is approved, the admin Pin Review screen provides a manual upload package for each draft: copy title, description, ordinary retailer destination, and selected board; use the board selector to change the destination if needed; create that public board in Pinterest once if it does not exist; open the hosted image to save it; then upload through Pinterest's own app or website. After uploading, optionally record the Pinterest Pin URL and mark the item as manually uploaded. Manual uploads use the separate `manual_published` status. When the saved Pinterest Pin URL contains a numeric Pin ID and OAuth analytics access is configured, the daily analytics sync can include that Pin alongside API-published Pins. Apply migration `202612060011_manual_pin_uploads.sql` before using this workflow. Manual upload tracking does not automate posting or claim a Pin was uploaded until the admin marks it.


## Product discovery adapter

The worker's `product_scout` tasks now call the optional eBay Browse API adapter. Without credentials, the task still completes its safe topic-level workflow and records a clear provider-not-configured result; it does not silently pretend that a search URL is a discovered product. When configured, individual eBay listings are saved idempotently in `agent_product_discoveries` and shown in Product Scout. Apply migration `202612110001_product_discoveries.sql` (or rerun the updated consolidated `supabase/setup_all.sql`) before running the live task. Add Production App ID/Client ID and Cert ID/Client Secret as `EBAY_CLIENT_ID` and `EBAY_CLIENT_SECRET` in the private `agent/.env`; never paste the secret into chat or commit it. This provider is used for product research only, not eBay affiliate promotion or Pin destinations.
