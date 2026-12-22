# JRC Market Hunter and Product Scout — local worker

The local Python worker is free to run. It uses the Python standard library plus the open-source Pillow image library. Startup validates required Supabase configuration, retries stale-task recovery when the network is not ready, and then continues polling with systemd restart protection.

## Current capabilities
- Maintains a rolling 30-day Pin plan at five commercial and two informational Pins per day, assigning a date, slot type, and position without approving or publishing anything.
- Prioritizes explicitly approved Pin-publishing tasks as soon as valid Pinterest credentials are configured; publishing remains single-threaded and each Pin is confirmed before the next write.
- Polls Supabase for free-source market scans, product-topic drafting, Pin-render tasks, and explicitly approved Pinterest publishing tasks; queues a free-source market scan about every 24 hours while the worker is online. Pinterest Trends supplements discovery when its separate read-only connection is configured.
- Uses Google Trends RSS and Google Autocomplete for scheduled discovery without requiring Pinterest OAuth. When the read-only Pinterest Trends connection is configured, it supplements those sources with growing Shopping Product Categories ranked separately by engagement, outbound clicks, and saves; category demographics, related searches, historical trend lines, forecasts where available; and growing Pinterest keywords.
- Retains all raw signals while applying a commercial-intent scorer with separate buyer-intent, product-fit, affiliate-fit, evidence-quality, and content-potential dimensions.
- Requires explicit shopping language plus a recognizable product/category before creating an opportunity; news, sports, and broadcast context is excluded from qualification.
- Leaves affiliate-fit unknown until a real affiliate route is verified. Pinterest platform interest signals are never treated as proof of purchases, sales, or commission eligibility.
- Stores opportunity history, source evidence, run metrics, and task logs.
- Builds the full manual Pin package (title, description, destination, canonical board assignment, and a hosted image asset) independently of Pinterest API approval. Manual upload remains available while API publishing is unavailable.
- Topic Pins first try free Openverse CC0/public-domain photographs, with product-relevance checks and Wikimedia excluded. Used source URLs are tracked per topic so a photo is not repeated; when no distinct suitable photo remains, the worker falls back to original topic-specific Pillow artwork. No retailer photos or paid image APIs are used.
- When Jim approves a Pinterest opportunity, queues two original informational/save-worthy Pin drafts by default (configurable with INFO_PIN_DRAFTS_PER_CANDIDATE). Drafts are linked directly to the opportunity, have no retailer destination, and do not require a product listing, Amazon account, or affiliate approval.
- Automatic topic production is capped at 25 generated informational Pins per market opportunity by default (`JRC_TOPIC_PIN_LIMIT`, configurable up to 100). The scheduler skips a capped topic and moves to the next ranked market; the task worker independently enforces the same cap so retries cannot exceed it.
- Retains unqualified Pinterest categories and keyword trends as raw research evidence; only topics that pass the initial product-intent screen appear in the opportunity radar.
- Recovers stale in-progress tasks after a restart.
- Assigns each Pin a consistent topic-matched public Pinterest board (for example, Gift Ideas for Women, Work Gear & Tools, or Pet Essentials). The Pin Review screen shows the assigned board and lets the admin change it from the canonical board list; that choice is saved with the Pin and copied into the manual upload package. At API publish time the worker reuses a matching public board or creates it if it does not exist. For manual uploads, create the named board in Pinterest once if it is not already present.
- Publishes only Pins explicitly approved by an admin through the dashboard, using the official Pinterest API v5. The queue operation is transactional; a queued Pin is published to its matched public board and the resulting Pinterest Pin/board IDs and URL are saved.
- Generates 2:3 editorial Pin layouts locally with Pillow, combining a distinct licensed Openverse photo when available with concise market-specific headlines and useful comparison/checklist content; original artwork is the fallback.
- The dashboard separately records manually observed Amazon shopping signals ("bought in past month", Amazon's Choice, regular price, deal price, deal label, evidence URL, and observation time); these observations do not count as verified listing facts or unlock Pin generation.
- Uploads finished graphics to the project's Supabase Storage bucket and attaches them to the corresponding Pin drafts. Rendering is idempotent and can recover drafts whose image-render task needs retrying.
- Captures explicit rejection reasons for research opportunities and Pins, preserving a 30-day review history so JRC can improve recommendations from your feedback.
- Validates Pin copy, HTTPS media/destination URLs, and published JRC guide destinations before a Pin can be marked ready.

## Broad market-discovery and publishing boundary
Free discovery runs without Pinterest OAuth using Google Trends RSS and Google Autocomplete. Pinterest Trends can supplement those sources when its separate read-only connection is configured, including shopping-category and keyword signals where the account permits them. These are interest and demand signals, not confirmed purchases or sales. Historical direction is only inferred when repeat observations exist; approximate RSS traffic is not category search volume. Retailer product listings, ASINs, prices, ratings, retailer product photos, and affiliate links are intentionally out of scope until JRC is approved for Amazon Associates and has a permitted product-data route.

## Scoring tests

From the repository root, run the scoring regression tests with:

```bash
python3 -m unittest discover -s agent -p 'test_*.py' -v
```

The tests cover product-intent qualification, category-only false positives, sports/broadcast exclusions, gift intent, and the rule that affiliate fit remains unverified until checked.

## Setup
1. In Supabase SQL Editor, run the entire `supabase/setup_all.sql` file once. It includes the current agent migrations through `202612190004` in order. This assumes the existing base schema migration `202611010001_initial_schema.sql` is already applied. Do not run the consolidated file and the individual agent migrations both; the individual files remain the source-of-truth history.
2. From the repository root, copy `agent/.env.example` to `agent/.env`.
3. Fill in `SUPABASE_URL` and `SUPABASE_SECRET_KEY` locally using the `sb_secret_...` key from Supabase Project Settings → API Keys. The secret key bypasses RLS: keep it only in this local file, never in React, Git, screenshots, or chat. The worker also supports the legacy `SUPABASE_SERVICE_ROLE_KEY` variable if you still use a legacy JWT key.
4. Create and activate a virtual environment, then install the image-rendering dependency:
   - `python3 -m venv .venv`
   - `source .venv/bin/activate`
   - `python -m pip install -r agent/requirements.txt`
For Pinterest market research, connect the read-only Trends API first: run `python3 agent/connect_pinterest_trends.py` from the repository root. Enter App ID `1650580` (the script offers this as its default) and the app secret when prompted; the secret is hidden while typing. This uses Pinterest's Client Credentials grant with only `user_accounts:read`, so no redirect URI, browser callback, or board/Pin publishing permission is needed. The script stores the app credentials and a separate Trends token in `agent/.env` with owner-only permissions, then immediately runs live read-only checks for engagement, outbound-click and save category rankings, category details/related searches, and growing keywords. The worker renews the Trends token automatically using the app credentials. Never paste the app secret or tokens into ChatGPT or commit `.env`.

The Trends verifier can be run again at any time with `.venv/bin/python agent/verify_pinterest_connection.py`; it makes Pinterest GET requests only and does not write to Supabase or publish anything. Once the Trends data is working, connect publishing separately only when you are ready: register `http://localhost:8765/callback` in the Pinterest developer app and run `python3 agent/connect_pinterest.py`. That second connection requests the board/Pin read and write scopes and stores the user-authorized publishing token. Keep `PINTEREST_ACCESS_TIER=trial` until Pinterest explicitly approves Standard access. Trial access supports API testing and read operations, but Pins and boards created with Trial access are visible only to their creator; Standard access is required for public distribution. The API environment is separate from the access tier: Trends reads use the production API, while publishing can be tested in Sandbox before public production publishing.

5. From the repository root, run `.venv/bin/python agent/preflight.py`. This performs read-only checks of the required database columns and Storage bucket; it does not change data.
6. If preflight passes, start the worker with `.venv/bin/python agent/worker.py`, or install the systemd service as described below.

Optional worker settings in `.env`:
- `POLL_SECONDS` (default `45`; allowed range `5`–`3600`)
- `STARTUP_RECOVERY_ATTEMPTS` (default `5`; bounded to `1`–`10`)
- `AUTO_SCAN_INTERVAL_HOURS` (default `24`; minimum `1`)
- `STALE_TASK_MINUTES` (default `60`; minimum `5`)
- `PIN_DRAFTS_PER_CANDIDATE` (default `5`; maximum `5`)
- `INFO_PIN_DRAFTS_PER_CANDIDATE` (default `2`; maximum `3`)

The startup retry handles temporary connectivity delays during boot; it does not replace checking the Supabase schema, Storage permissions, or a live worker run after deployment. The update script also runs a temporary Supabase Storage upload/read/delete probe and prints a sanitized summary of recent tasks and Pin drafts after the worker starts. The probe object is removed immediately.

## External data and affiliate access constraints

- **Pinterest Trends API:** The official v5 API exposes growing Shopping Product Categories ranked by engagement type, including overall engagement, outbound clicks, and saves. Category details include demographic breakdowns, related searches, historical time series, and forecast series where available. The endpoints require the `user_accounts:read` OAuth scope. See https://developer.pinterest.com/docs/api/v5/trends_product_categories_trending-list/ and https://developer.pinterest.com/docs/api/v5/trends_product_categories_details-list/.
- **Pinterest keyword trends:** The existing official growing-keyword endpoint remains part of the scan. Keyword growth and relative-interest series are discovery evidence, not absolute search volume or sales.
- **Amazon:** No Amazon product API, scraping, listing verification, or affiliate links are used in this phase. Amazon integration is a later upgrade after Associates approval and access to a permitted product-data source.

The agent keeps Pinterest category discovery, topic scoring, informational content drafting, Pin approval, publishing, and Pin performance analytics separate. No marketplace credentials are required for the first phase.

## First foundation milestone: completion criteria

The Pinterest discovery foundation is ready for a controlled Ubuntu validation when all of the following are true:
- The ordered database migrations have been applied successfully.
- The worker starts with the local secret key and reaches Supabase without repeated connection errors.
- A queued market scan completes and records source/run metrics.
- Pinterest Trends returns shopping categories and keyword trends, with category details stored as research signals.
- An approved opportunity produces informational Pin drafts with no Amazon or retailer dependency.
- Re-queuing the same topic reuses its candidate, Pins, and guide rather than duplicating them.
- Listing verification, affiliate approval, and publishing remain separate human-controlled steps.

Automated CI uses mocked database responses; it proves application logic and frontend build, not live Supabase integration. Run `python3 preflight.py` on Ubuntu before starting the worker. It validates the required PostgREST schema and Storage bucket using read-only requests. A successful preflight does not upload a file or prove Storage write permission; the first controlled render task must confirm that separately.

## Current limitations / next build layers
- Discovery now uses Pinterest Shopping Product Categories and Pinterest keyword trends as its only scheduled source. It ranks platform engagement, outbound-click, save, demographic, related-search, and historical signals; none of these metrics is represented as confirmed sales.
- The Pinterest-first workflow creates informational Pin drafts when an opportunity is approved. It does not create product candidates or commercial retailer Pins in this phase.
- The current premium editorial templates are a stronger creative baseline, not a guarantee of reach or saves. Improve topic-specific copy and design using measured Pin performance once enough data accumulates.
- Pinterest Trial access can create boards and Pins, but those creations are visible only to the creator. Standard access is required for public audience distribution. The API environment and access tier are tracked separately: use the production API host for Trends reads, and keep the access tier set to trial until Pinterest confirms Standard access.
- A dashboard approval is the explicit authorization to publish that individual Pin. Approval atomically changes its state to queued and creates a worker task. The worker validates the destination, finds the exact matching public board or creates it, then creates the Pin and records the returned IDs and URL. Definite failures can be corrected and retried manually; ambiguous API outcomes are marked `publish_unknown` and are never automatically retried. JRC must first receive Pinterest API access and configure a token with `boards:read`, `boards:write`, `pins:read`, and `pins:write` scopes. No static board ID is required. Configure `PINTEREST_CLIENT_ID`, `PINTEREST_CLIENT_SECRET`, `PINTEREST_REFRESH_TOKEN`, and the initial `PINTEREST_ACCESS_TOKEN` locally. The worker refreshes the access token before expiry and atomically stores rotated tokens in the private local `.env` file (mode 0600); credentials are never printed. A bare access token without refresh credentials can expire and interrupt publishing.
- When an admin deliberately publishes a generated guide, the article manager fills in the linked Pins' empty destination URLs using `VITE_PUBLIC_SITE_URL` (or the current site origin). Existing destinations are preserved. The Pins still require individual review and approval.
- Next layers: improve Pinterest category scoring using JRC Pin analytics, validate live Pinterest Trends reads with the approved OAuth token, then add Amazon product discovery only after Amazon Associates approval.


## One-command Ubuntu update after migrations

After applying the base schema and current agent migrations listed in the Setup section above, switch to the intended development branch and run:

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



## Phase 1 final verification

Run `bash agent/phase1-final-check.sh` from a development checkout after fetching the Phase 1 branch. This performs the full Python and frontend test/build checks, then runs the read-only Supabase preflight and Phase 1 acceptance report.

Unlike `update-and-validate.sh`, this final-check script does **not** install/restart the worker service, upload a Storage probe, mutate database rows, approve Pins, or publish anything. It preserves existing local changes and refuses to run from `main` or `master`.


### Manual Pinterest analytics fallback

If Pinterest API analytics access is unavailable, open **Review Pins → Publishing history and advanced Pin controls** for a published Pin and expand **Enter analytics manually**. Enter that Pin's impressions, saves, outbound clicks, and Pin clicks for the selected date range. The worker verifies the saved Pinterest Pin ID before storing the snapshot. Manual snapshots are labeled separately and protected from being overwritten by a later API sync for the same date range.
