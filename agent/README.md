# JRC Market Hunter and Product Scout — local worker

The local Python worker is free to run. It uses the Python standard library plus the open-source Pillow image library.

## Current capabilities
- Polls Supabase for `market_scan` and `product_scout` tasks.
- Reads the public Google Trends US RSS feed.
- Retains all raw signals while applying a commercial-intent scorer with separate buyer-intent, product-fit, affiliate-fit, evidence-quality, and content-potential dimensions.
- Requires explicit shopping language plus a recognizable product/category before creating an opportunity; news, sports, and broadcast context is excluded from qualification.
- Leaves affiliate-fit at unknown/zero until a real affiliate route is verified; one Google Trends RSS feed is treated as weak evidence, not corroboration.
- Stores opportunity history, source evidence, run metrics, and task logs.
- Turns an approved opportunity into an Amazon search lead.
- Lets a user queue an imported Pinterest trend as an exploratory product-research lead without promoting it to a qualified opportunity; the candidate keeps a foreign-key link to its originating research signal.
- Recovers stale in-progress tasks after a restart.
- The Product Scout dashboard records listing facts checked by the user and can create five distinct commercial Pin drafts for a verified candidate.
- The dashboard separately records manually observed Amazon shopping signals ("bought in past month", Amazon's Choice, regular price, deal price, deal label, evidence URL, and observation time); these observations do not count as verified listing facts or unlock Pin generation.
- Renders original 2:3 JRC Pin graphics locally with Pillow, placing an authorized product photo in the hero area, and uploads them to the project's Supabase Storage bucket.

## Important Amazon boundary
The worker does **not** scrape Amazon pages or invent ratings, review counts, prices, delivery estimates, images, or affiliate eligibility. It creates an Amazon search URL. The dashboard requires the live listing details to be checked and recorded. Shipping estimates depend on delivery address and can change. Official automated product data should be added only through Amazon's authorized Creators API once the Associates account meets Amazon's current access requirements.

## Scoring tests

From the repository root, run the scoring regression tests with:

```bash
python3 -m unittest discover -s agent -p 'test_*.py' -v
```

The tests cover product-intent qualification, category-only false positives, sports/broadcast exclusions, gift intent, and the rule that affiliate fit remains unverified until checked.

## Setup
1. Apply migrations in order:
   - `202612060001_agent_market_hunter.sql`
   - `202612060002_product_scout.sql`
   - `202612060003_research_signal_product_scout.sql`
   - `202612060004_amazon_signal_evidence.sql`
2. Copy `.env.example` to `.env`.
3. Fill in `SUPABASE_URL` and `SUPABASE_SECRET_KEY` locally using the `sb_secret_...` key from Supabase Project Settings → API Keys. The secret key bypasses RLS: keep it only in this local file, never in React, Git, screenshots, or chat. The worker also supports the legacy `SUPABASE_SERVICE_ROLE_KEY` variable if you still use a legacy JWT key.
4. Create and activate a virtual environment, then install the image-rendering dependency:
   - `python3 -m venv .venv`
   - `source .venv/bin/activate`
   - `pip install -r requirements.txt`
5. Run `python3 worker.py`.

No Python packages need installing for the current worker.

## External data and affiliate access constraints

Checked December 2026:

- **Google Trends API:** Google's official API remains an alpha with access limited to selected testers. Until JRC is accepted, the worker uses the public Trending Now RSS feed; it does not have reliable programmatic access to arbitrary keyword history or related-query data. See https://developers.google.com/search/apis/trends
- **Amazon product data:** The Creators API requires final acceptance into Amazon Associates and at least 10 qualifying sales in the previous 30 days before API access. Until eligible, Product Scout must continue using search leads and manually verified listing details. See https://affiliate-program.amazon.com/creatorsapi/docs/
- **eBay product data:** eBay's Developer Program advertises a free tier and Browse API search, making it a possible additional product-data adapter. Production access and permitted use must be checked before integration. See https://developer.ebay.com/
- **eBay affiliate promotion:** EPN's current Network Agreement permits affiliate links on social sites that allow them, but lists promotion through generative-AI tools as a method requiring prior written approval. Because JRC uses an AI-assisted content workflow, do not promote eBay links until EPN confirms the workflow is approved. See https://partnernetwork.ebay.com/page/network-agreement

These constraints are why the research engine separates product discovery from affiliate verification and never treats a product search result as proof that JRC can monetize it.

## Current limitations / next build layers
- Commercial scoring is a transparent heuristic, not proof of demand, conversion, or sales. Current discovery still uses one Google Trends RSS feed; qualified records require product and affiliate verification.
- Product Scout currently creates Amazon search leads from either a qualified opportunity or a manually imported Pinterest trend. Trend-origin leads are explicitly exploratory; human verification is required for Amazon listing data and affiliate eligibility.
- Pin graphics place a real product photo in the visual hero area. The image URL must come from an authorized API or a source whose reuse terms permit it; configure exact hostnames in `ALLOWED_PRODUCT_IMAGE_HOSTS`. Amazon listing images must not be manually copied outside Amazon's approved image/API terms.
- Product photos must come from an authorized API or a source whose reuse terms permit it. The worker blocks rendering/upload without a verified image URL.
- Pin drafts remain in draft status and have no affiliate destination until a compliant link and destination page are available.
- Next layers: corroborate trends across multiple sources, improve taxonomy and seasonal planning, authorized product-data adapter, image/template generation, JRC guide-page drafting, analytics ingestion, and approval-controlled scheduling/publishing.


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
