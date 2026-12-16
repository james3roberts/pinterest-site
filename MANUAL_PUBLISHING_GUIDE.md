# JRC Market Hunter — Manual Publishing Guide

This guide matches the current `main` branch workflow. It is for manual public posting while Pinterest API access is Trial. It does not require Standard API access or affiliate approval.

## 1. Update the local computer safely

The working app is now on `main`. Do not use the older `agent/update-and-validate.sh` script for this update; it is tied to `agent-foundation`.

From Ubuntu:

```bash
cd ~/JRC/pinterest-site
git status --short --branch
git fetch origin
git switch main 2>/dev/null || git switch --track -c main origin/main
git pull --ff-only origin main
```

If Git reports local changes, a branch conflict, or a non-fast-forward condition, stop and keep the output. Do not use `reset --hard`, `git clean`, or overwrite local files.

## 2. Apply the one new database migration

In Supabase Dashboard → SQL Editor, run this idempotent migration once:

```sql
ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS manual_upload_copied_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_manual_upload_copied
  ON public.pinterest_pins(manual_upload_copied_at DESC)
  WHERE status = 'ready' AND manual_upload_copied_at IS NOT NULL;
```

Do not rerun or manually edit other migrations unless preflight identifies a specific missing migration.

## 3. Validate and identify the actual Pinterest boards

From the repository root:

```bash
.venv/bin/python agent/preflight.py
.venv/bin/python agent/board_inventory_report.py
```

The board report is read-only. It compares the actual boards in the connected Pinterest account with the assigned board for each approved Pin. It labels each assignment as an exact public-board match, alias needing confirmation, private-only board, or a public board that must be created. It also lists drafts separately as **NOT APPROVED — DO NOT POST**.

Run the fresh-batch report as well:

```bash
.venv/bin/python agent/fresh_pin_batch_report.py --hours 36
```

This read-only report lists only draft/ready Pins created in the last 36 hours and prints the manual-post package (title, description, hashtags, image, destination, exact assigned board) alongside the linked research topic, opportunity score, stored evidence, and source URLs. It does not approve or publish anything. If it reports no fresh Pins, do not substitute older drafts into the baseline test.

If the board report says OAuth is missing or expired, use:

```bash
python3 agent/connect_pinterest.py
```

Complete the authorization locally. Never paste the app secret, access token, refresh token, or `agent/.env` into chat. The report requires Pinterest board-read permission. If it cannot verify the account boards, do not guess which board exists; use the report after the connection is fixed.

## 4. Open Market Hunter

Open:

`https://jrc-pin-site.netlify.app/admin/login`

Sign in, then open **Pin Review** (route `/admin/pins`). The screen groups the next scheduled review batch by assigned Pinterest board. It may show several Pins at once; it is not a one-Pin-at-a-time queue.

For each Pin, inspect the actual image, title, description, destination URL, and board. Approve only Pins that meet the quality bar. Reject weak, duplicate, misleading, or visually broken Pins. Incomplete drafts stay out of the approval batch.

If the production page has not deployed yet, use the known PR preview only as a temporary check:
`https://deploy-preview-28--jrc-pin-site.netlify.app/admin/login`.
A preview is not the production URL.

## 5. Publish approved Pins manually

After approval, use the **Approved — ready to copy** section. It groups Pins by their assigned board.

For each approved Pin:

1. Confirm its board against the board inventory report. If the report says **CREATE PUBLIC BOARD**, create that exact public board in Pinterest first. If it says **ALIAS MATCH**, confirm the existing board is genuinely the right destination before using it. Never assume an assigned board already exists.
2. Tap **Open image to save** and save the original Pin image.
3. Use **1 · Copy title**, **2 · Copy description**, and **3 · Copy link** (commercial Pins only). Use **Copy board** for the exact board name. Paste each item into its matching Pinterest field.
4. In Pinterest, create a Pin using the saved image. Choose the verified public board. Commercial Pins need their destination URL; informational Pins may omit it.
5. Open the destination and confirm it is relevant and works before publishing. Ordinary retailer links are allowed; use affiliate links only after JRC is approved by the relevant program and the link is authorized.
6. Publish the Pin in Pinterest.
7. Back in Market Hunter, paste the new Pin's canonical URL, for example `https://www.pinterest.com/pin/123456789/`, into **Pinterest Pin URL after posting**.
8. Tap **I posted this Pin** and wait for the success message. The URL must be a canonical Pinterest Pin URL containing the numeric Pin ID; a shortened `pin.it` link is not accepted by the current parser.

Only tap **I copied all fields — awaiting upload** after all the fields have actually been copied. This moves the package from the new-copy queue to **Copied — awaiting upload**; it does not mean the Pin has been published. You can still enter its canonical URL and tap **I posted this Pin** from the copied section after the Pin is live.

Do not mark a Pin posted before it is live. Manual uploads are recorded separately from API-published Pins.

## 6. Analytics and the two-week test

The analytics panel may show a 90-day organic snapshot after a valid Pinterest Pin ID has been recorded and the account token has the required analytics permissions. Use Pinterest Analytics directly as the source of truth if Market Hunter cannot sync the metrics.

Track daily:
- New Pins actually published.
- Impressions and saves.
- Pin clicks.
- Outbound clicks.
- Topics and individual Pins producing outbound clicks.

Outbound clicks are the primary traffic signal. Impressions and saves alone do not show that someone visited a retailer. Do not confuse Pinterest outbound clicks with affiliate clicks, purchases, or commissions.

## 7. Safety rules

- Do not add affiliate links until the relevant affiliate program has approved JRC and the link is authorized.
- Do not backfill affiliate links into older Pins as part of this test.
- Do not publish broken, irrelevant, or unverified destinations.
- Do not publish weak Pins just to hit a daily number.
- Do not delete queue records or blindly retry failed publishing tasks.
- Do not restart the Ubuntu worker just to use the web review and manual-upload screen. Keep the existing service running normally.

## Troubleshooting

- **No Pins waiting for review:** refresh the queue. The worker may still be researching or rendering.
- **Drafts still being finished:** read the missing-item labels. Do not approve incomplete drafts.
- **Copy button does not work:** use the visible text and copy it manually; browser clipboard permissions can block one-tap copying.
- **Board report cannot connect:** finish Pinterest OAuth locally and rerun the read-only report. Do not paste credentials into chat.
- **Image will not open or save:** do not substitute a screenshot or unrelated retailer image. Leave the Pin unpublished.
- **Preflight fails:** stop and share the error output with secrets removed. Do not paste `.env` values.
- **Analytics are blank:** verify the Pin is live and its canonical URL was recorded, then check Pinterest Analytics directly. Missing API permission does not mean the Pin has no performance.
