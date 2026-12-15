# JRC Market Hunter — Manual Publishing Guide

This guide covers the current Trial-access workflow. It does not require Pinterest Standard API access or affiliate approval.

## 1. Start the worker (Ubuntu computer)

After pulling the latest `agent-foundation` branch, run:

```bash
cd ~/JRC/pinterest-site && bash ./agent/update-and-validate.sh
```

Let it finish. A successful run should show:
- Python compilation and the full worker test suite passed.
- Supabase schema preflight passed.
- Supabase Storage upload, public read, authenticated read, and cleanup passed.
- `jrc-market-hunter.service` is active.

If a check fails, stop there and keep the complete terminal output. Do not repeatedly rerun the script without fixing the reported problem. Never paste credentials or the contents of `agent/.env` into chat.

## 2. Open the Pin review queue

1. Open the current JRC Market Hunter website and sign in at `/admin/login`.
2. From the admin dashboard, open **Pin Review & Approval**. The direct route is `/admin/pins`.
3. The review screen shows one completed draft at a time. Check the actual image, title, description, destination, and suggested board.

A draft that is still missing a photo, title, description, or (for a commercial Pin) destination will appear under the incomplete-drafts message and cannot be approved yet.

## 3. Approve or reject

- Tap **YES** (or swipe right) only when the Pin is genuinely good enough to publish.
- Tap **NO** (or swipe left) to reject it. The quick-review decision is saved as feedback.
- For a more detailed rejection reason, use **Reject & explain why** in the advanced controls. Choose the main reason and add a note when useful.

Do not approve a Pin just to clear the queue. Rejections are useful training feedback.

## 4. Publish an approved Pin manually

After approval, find **Approved — ready to post**:

1. Review the image and copy package again.
2. Tap **Open image to save** and save the image to your phone or computer.
3. Tap **Copy all details**. The package contains the title, description, hashtags, destination, and board.
4. In Pinterest, create a new Pin and upload the saved image.
5. Paste the title and description, add the destination URL for a commercial Pin, and choose the named board. Create that board in Pinterest first if it does not exist.
6. Before posting, confirm the destination opens the intended retailer/search page. These are ordinary non-affiliate links unless JRC has separately been approved and an authorized affiliate link is deliberately supplied.
7. Publish the Pin in Pinterest.

Informational Pins may have no destination link. Commercial/shopping Pins must have a destination link.

## 5. Record the successful upload

Back in Market Hunter:

1. If possible, paste the new Pin's canonical URL into **Pinterest link after posting**. A URL such as `https://www.pinterest.com/pin/123456789/` is supported. A short `pin.it` share link is not accepted by the current ID parser.
2. Tap **I posted this Pin**.
3. Wait for the success message and refresh. The Pin should move into publishing history as **manual_published**.

The Pinterest URL is optional for recording the upload, but saving the canonical URL is strongly recommended. It gives the system the Pin ID needed for per-Pin analytics, if the configured Pinterest token has the required analytics access. Do not mark a Pin as posted until it is actually live.

The current screen presents one approved Pin at a time. After recording it, the next approved Pin should appear.

## 6. Two-week test: what to watch

The purpose of this test is to learn which Pins attract meaningful outbound traffic, not to maximize the number published.

Keep a simple daily record from Pinterest Analytics:
- Date and number of new Pins published.
- Impressions.
- Saves.
- Pin clicks.
- Outbound clicks.
- Which topics or individual Pins produced the outbound clicks.

Use outbound clicks as the primary traffic signal. Impressions and saves are useful context, but they are not evidence that someone visited a retailer. Compare results over several days and across topics; do not change direction because of one unusually good or bad day.

If per-Pin analytics do not appear in Market Hunter, continue using Pinterest Analytics as the source of truth for the test. The local worker can only sync metrics when the Pinterest account token, permissions, and Pin IDs support the requested analytics endpoint.

## 7. Important boundaries during the test

- Do not add affiliate links until the relevant affiliate program has approved JRC and the link is authorized.
- Do not edit or backfill affiliate links into the existing Pins as part of this test.
- Do not publish a Pin with a broken, irrelevant, or unverified destination.
- Do not approve weak or duplicate content just to meet a daily number.
- Do not change worker settings, delete queue records, or rerun failed publishing tasks blindly.
- Keep the Ubuntu worker running. It checks for work on its normal schedule; the dashboard is for reviewing and recording decisions.

## Troubleshooting

- **No Pins waiting for review:** use **Check again** or **Refresh drafts**. The worker may still be researching or rendering. Check the terminal's launch-status summary and recent service logs if the queue stays empty.
- **Drafts still being finished:** read the missing-item labels. A photo or destination may still be missing; do not approve incomplete drafts.
- **Copy button does not work:** use the displayed text and copy it manually. Browser clipboard permissions can block one-tap copying.
- **Image will not open or save:** do not publish a screenshot or a different product photo as a substitute. Keep the Pin in the queue and report the failure.
- **Storage or schema validation fails:** stop and share the error output with secrets removed. Do not paste `.env` values.
- **Analytics are blank:** first verify the Pin was actually published and its canonical Pinterest URL was recorded. Missing API permission does not mean the Pin has no performance; check Pinterest Analytics directly.
