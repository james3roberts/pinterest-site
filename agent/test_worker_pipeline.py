import unittest
from unittest.mock import patch

import worker
from content_pipeline import build_informational_pin_drafts, build_pin_drafts


class ProductScoutPipelineTests(unittest.TestCase):
    def test_unverified_opportunity_can_create_daily_save_first_info_pins_without_product_claims(self):
        calls = []
        pin_rows = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "opportunity-1", "niche": "Kitchen",
                         "opportunity_title": "insulated lunch bags", "score": 52}]
            if table == "agent_research_items" and method == "GET":
                return [{"id": "signal-1", "source_name": "Google Trends RSS",
                         "source_url": "https://trends.google.com/trending",
                         "headline": "insulated lunch bags",
                         "summary": "A discovery signal, not product evidence",
                         "observed_at": "2026-12-06T12:00:00Z", "metadata": {}}]
            if table == "agent_product_candidates" and method == "GET":
                return []
            if table == "agent_product_candidates" and method == "POST":
                self.assertEqual(payload["status"], "needs_listing_review")
                self.assertIn("search lead only", payload["research_notes"])
                self.assertTrue(payload["amazon_search_url"].startswith("https://www.amazon.com/s?"))
                return [{"id": "candidate-1"}]
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                pin_rows.extend(payload)
                return [{"id": f"pin-{index}", "image_url": None} for index, _ in enumerate(payload, start=1)]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                self.assertEqual(payload["task_type"], "pin_render")
                return [{"id": "render-task"}]
            if table == "articles" and method == "GET":
                return []
            if table == "articles" and method == "POST":
                self.assertEqual(payload["status"], "draft")
                self.assertTrue(payload["agent_generated"])
                return [{"id": "article-1", "slug": payload["slug"], "status": "draft"}]
            if table == "agent_tasks" and method == "PATCH" and "task-1" in query:
                return [{"id": "task-1"}]
            return []

        task = {"id": "task-1", "input": {"opportunity_id": "opportunity-1"}}
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "log"):
            worker.process_product_scout(task)

        self.assertEqual(len(pin_rows), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in pin_rows))
        self.assertTrue(all(row.get("destination_url") is None for row in pin_rows))
        completion = next(payload for table, method, payload, query in calls
                          if table == "agent_tasks" and method == "PATCH" and "task-1" in query)
        self.assertEqual(completion["status"], "completed")
        self.assertEqual(completion["result"]["pin_drafts_created"], 2)
        self.assertTrue(completion["result"]["commercial_drafts_blocked_pending_listing_verification"])
        self.assertFalse(completion["result"]["affiliate_destination_added"])
        self.assertTrue(completion["result"]["listing_verification_required_for_product_claims"])
        destination_repairs = [payload for table, method, payload, _ in calls
                               if table == "pinterest_pins" and method == "PATCH"
                               and payload and payload.get("destination_url")]
        self.assertFalse(destination_repairs)



    def test_verified_listing_still_gets_no_commercial_pin_or_link_before_affiliate_integration(self):
        calls = []
        inserted = []
        candidate = {
            "id": "candidate-verified",
            "status": "verified",
            "product_title": "Insulated lunch bags",
            "amazon_url": "https://www.amazon.com/dp/B0ABC12345",
            "asin": "B0ABC12345",
            "listing_verified_at": "2026-12-19T12:00:00Z",
            "affiliate_status": "unknown",
            "affiliate_url": None,
            "affiliate_link_verified_at": None,
        }

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_product_candidates" and method == "GET":
                return [candidate]
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{"id": f"pin-{index}", "image_url": None} for index, _ in enumerate(payload)]
            if table == "agent_tasks" and method == "GET":
                return []
            return [{"id": "render-task"}] if method == "POST" else []

        with patch.dict("os.environ", {
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "true",
            "JRC_AMAZON_ASSOCIATES_APPROVED": "false",
            "JRC_PIN_RENDER_ENABLED": "false",
            "INFO_PIN_DRAFTS_PER_CANDIDATE": "2",
        }, clear=False), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "remaining_daily_commercial_pin_budget", return_value=10), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=10):
            result = worker.create_pin_drafts_for_candidate(
                "candidate-verified", "Insulated lunch bags", "opportunity-1",
            )

        self.assertTrue(result["listing_verified"])
        self.assertFalse(result["affiliate_integration_ready"])
        self.assertTrue(result["commercial_blocked"])
        self.assertEqual(result["commercial_ready"], 0)
        self.assertEqual(len(inserted), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in inserted))
        self.assertTrue(all(row.get("destination_url") is None for row in inserted))
        self.assertFalse(any(
            row.get("destination_url")
            for table, method, payload, _ in calls
            if table == "pinterest_pins" and method == "POST"
            for row in (payload if isinstance(payload, list) else [payload])
            if isinstance(row, dict)
        ))


    def test_commercial_pin_destination_requires_both_approval_flags_and_verified_affiliate_url(self):
        affiliate_url = "https://www.amazon.com/dp/B0ABC12345?tag=jrc-20"
        candidate = {
            "id": "candidate-affiliate-ready",
            "status": "verified",
            "product_title": "Insulated lunch bags",
            "amazon_url": "https://www.amazon.com/dp/B0ABC12345",
            "asin": "B0ABC12345",
            "listing_verified_at": "2026-12-19T12:00:00Z",
            "affiliate_status": "eligible",
            "affiliate_url": affiliate_url,
            "affiliate_link_verified_at": "2026-12-19T12:30:00Z",
        }
        inserted = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_product_candidates" and method == "GET":
                return [candidate]
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{**row, "id": f"pin-{index}"} for index, row in enumerate(payload)]
            return []

        with patch.dict("os.environ", {
            "JRC_AFFILIATE_INTEGRATION_ENABLED": "true",
            "JRC_AMAZON_ASSOCIATES_APPROVED": "true",
            "JRC_PIN_RENDER_ENABLED": "false",
            "PIN_DRAFTS_PER_CANDIDATE": "1",
            "INFO_PIN_DRAFTS_PER_CANDIDATE": "0",
        }, clear=False), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "remaining_daily_commercial_pin_budget", return_value=5), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=0):
            result = worker.create_pin_drafts_for_candidate(
                "candidate-affiliate-ready", "Insulated lunch bags", "opportunity-1",
            )

        self.assertTrue(result["listing_verified"])
        self.assertTrue(result["affiliate_integration_ready"])
        self.assertEqual(result["commercial_ready"], 1)
        self.assertEqual(len(inserted), 1)
        self.assertEqual(inserted[0]["pin_type"], "commercial")
        self.assertEqual(inserted[0]["destination_url"], affiliate_url)

    def test_retry_reuses_existing_candidate_pins_without_duplicate_inserts(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1",
                    "niche": "Kitchen",
                    "opportunity_title": "insulated lunch bags",
                    "score": 52,
                }]
            if table == "agent_research_items" and method == "GET":
                return []
            if table == "agent_product_candidates" and method == "GET":
                return [{"id": "candidate-existing"}]
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": f"pin-existing-{index}", "title": row["title"], "image_url": f"https://assets.example/pin-{index}.png"}
                    for index, row in enumerate(
                        build_pin_drafts("insulated lunch bags", max_drafts=5)
                        + build_informational_pin_drafts("insulated lunch bags", max_drafts=2),
                        start=1,
                    )
                ]
            if table == "articles" and method == "GET":
                return [{
                    "id": "article-existing",
                    "title": "Existing guide",
                    "slug": "existing-guide",
                    "status": "draft",
                }]
            if table == "agent_tasks" and method == "PATCH":
                return [{"id": "task-retry"}]
            return []

        task = {"id": "task-retry", "input": {"opportunity_id": "opportunity-1"}}
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "log"):
            worker.process_product_scout(task)

        inserts = [(table, payload) for table, method, payload, _ in calls if method == "POST"]
        self.assertEqual(inserts, [])
        self.assertTrue(any(
            table == "agent_tasks" and method == "PATCH" and payload["status"] == "completed"
            for table, method, payload, _ in calls
        ))

    def test_retry_does_not_downgrade_verified_candidate_status(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1", "niche": "Kitchen",
                    "opportunity_title": "insulated lunch bags", "score": 52,
                }]
            if table == "agent_research_items" and method == "GET":
                return []
            if table == "agent_product_candidates" and method == "GET":
                return [{"id": "candidate-verified", "status": "verified"}]
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": f"pin-{index}", "title": row["title"], "image_url": f"https://assets.example/{ 'one' if index == 1 else index }.png"}
                    for index, row in enumerate(
                        build_pin_drafts("insulated lunch bags", max_drafts=5)
                        + build_informational_pin_drafts("insulated lunch bags", max_drafts=2),
                        start=1,
                    )
                ]
            if table == "articles" and method == "GET":
                return [{"id": "article-1", "title": "Guide", "slug": "guide", "status": "draft"}]
            return []

        task = {"id": "task-verified-retry", "input": {"opportunity_id": "opportunity-1"}}
        with patch.object(worker, "db", side_effect=fake_db), patch.object(worker, "log"):
            worker.process_product_scout(task)

        candidate_updates = [
            payload for table, method, payload, _ in calls
            if table == "agent_product_candidates" and method == "PATCH"
        ]
        self.assertFalse(any("status" in payload for payload in candidate_updates))

    def test_invalid_task_input_fails_without_creating_content(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "log"):
            worker.process_product_scout({"id": "task-2", "input": {}})

        self.assertFalse(any(method == "POST" for _, method, _, _ in calls))
        failure = next(payload for table, method, payload, query in calls
                       if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(failure["status"], "failed")
        self.assertIn("exactly one", failure["error_message"])



class ProductScoutRecoveryHelperTests(unittest.TestCase):
    def test_existing_incomplete_pin_batch_queues_one_render_task(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": "pin-done", "title": build_pin_drafts("Lunch bags", max_drafts=1)[0]["title"], "image_url": "https://assets.example/done.png"},
                    {"id": "pin-missing", "title": build_informational_pin_drafts("Lunch bags", max_drafts=1)[0]["title"], "image_url": None},
                ]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                return [{"id": "render-task"}]
            return []

        with patch.dict("os.environ", {"PIN_DRAFTS_PER_CANDIDATE": "1", "INFO_PIN_DRAFTS_PER_CANDIDATE": "1", "JRC_PIN_RENDER_ENABLED": "true"}), patch.object(worker, "db", side_effect=fake_db):
            count = worker.create_pin_drafts_for_candidate("candidate-9", "Lunch bags", None)

        self.assertEqual(count["present"], 2)
        self.assertEqual(count["unrendered"], 1)
        render_inserts = [
            payload for table, method, payload, _ in calls
            if table == "agent_tasks" and method == "POST"
        ]
        self.assertEqual(len(render_inserts), 1)
        self.assertEqual(render_inserts[0]["task_type"], "pin_render")
        self.assertEqual(render_inserts[0]["input"]["candidate_id"], "candidate-9")
        self.assertFalse(any(table == "pinterest_pins" and method == "POST" for table, method, _, _ in calls))

    def test_render_task_is_not_queued_until_graphic_preview_is_approved(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [{
                    "id": "pin-text-only",
                    "title": build_pin_drafts("Lunch bags", max_drafts=1)[0]["title"],
                    "image_url": None,
                }]
            if table == "agent_tasks" and method == "GET":
                return []
            return []

        with patch.dict("os.environ", {
            "PIN_DRAFTS_PER_CANDIDATE": "1",
            "INFO_PIN_DRAFTS_PER_CANDIDATE": "0",
            "JRC_PIN_RENDER_ENABLED": "false",
        }), patch.object(worker, "db", side_effect=fake_db):
            count = worker.create_pin_drafts_for_candidate("candidate-10", "Lunch bags", None)

        self.assertEqual(count["present"], 1)
        self.assertEqual(count["unrendered"], 1)
        self.assertFalse(count["render_task_queued"])
        self.assertFalse(any(table == "agent_tasks" and method == "POST" for table, method, _, _ in calls))

    def test_partial_pin_batch_is_topped_up_without_duplicate_existing_draft(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET" and "created_at=gte." in query:
                if "pin_type=eq.commercial" in query:
                    return [{"id": f"recent-commercial-{index}"} for index in range(4)]
                if "pin_type=eq.informational" in query:
                    return []
            if table == "pinterest_pins" and method == "GET":
                return [{
                    "id": "pin-first",
                    "title": build_pin_drafts("Lunch bags", max_drafts=1)[0]["title"],
                    "image_url": None,
                }]
            if table == "pinterest_pins" and method == "POST":
                return [{"id": "pin-second", "title": payload[0]["title"], "image_url": None}]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                return [{"id": "render-task"}]
            return []

        with patch.dict("os.environ", {"PIN_DRAFTS_PER_CANDIDATE": "1", "INFO_PIN_DRAFTS_PER_CANDIDATE": "1"}), patch.object(worker, "db", side_effect=fake_db):
            state = worker.create_pin_drafts_for_candidate("candidate-partial", "Lunch bags", None)

        inserts = [payload for table, method, payload, _ in calls
                   if table == "pinterest_pins" and method == "POST"]
        self.assertEqual(len(inserts), 1)
        self.assertEqual(len(inserts[0]), 1)
        self.assertEqual(state["created"], 1)
        self.assertEqual(state["present"], 2)
        self.assertEqual(state["unrendered"], 2)

    def test_existing_pending_render_task_prevents_duplicate_render_task(self):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [
                    {"id": "pin-missing", "title": build_pin_drafts("Lunch bags", max_drafts=1)[0]["title"], "image_url": None},
                    {"id": "pin-info", "title": build_informational_pin_drafts("Lunch bags", max_drafts=1)[0]["title"], "image_url": None},
                ]
            if table == "agent_tasks" and method == "GET":
                return [{"id": "render-existing"}]
            return []

        with patch.dict("os.environ", {"PIN_DRAFTS_PER_CANDIDATE": "1", "INFO_PIN_DRAFTS_PER_CANDIDATE": "1"}), patch.object(worker, "db", side_effect=fake_db):
            count = worker.create_pin_drafts_for_candidate("candidate-10", "Lunch bags", None)

        self.assertEqual(count["present"], 2)
        self.assertEqual(count["unrendered"], 2)
        self.assertFalse(any(
            table == "agent_tasks" and method == "POST"
            for table, method, _, _ in calls
        ))


class PinterestAnalyticsSyncTests(unittest.TestCase):
    def test_analytics_sync_selects_recent_manual_and_api_pins(self):
        calls = []
        pin_rows = [
            {"id": "manual-pin", "pinterest_pin_id": "123456789", "manual_published_at": "2026-12-14T18:00:00Z"},
            {"id": "api-pin", "pinterest_pin_id": "987654321", "published_at": "2026-12-14T17:00:00Z"},
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return pin_rows
            if table == "pinterest_pin_analytics" and method == "POST":
                return [{"id": "snapshot"}]
            return []

        requested_urls = []

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"IMPRESSION": 12, "OUTBOUND_CLICK": 2}'

        def fake_urlopen(request, timeout=25):
            requested_urls.append(request)
            return FakeResponse()

        with patch.dict("os.environ", {"PINTEREST_ACCESS_TOKEN": "test-token"}), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker.urllib.request, "urlopen", side_effect=fake_urlopen):
            result = worker.sync_pinterest_pin_analytics()

        pin_query = next(query for table, method, _, query in calls
                         if table == "pinterest_pins" and method == "GET")
        self.assertIn("created_at.desc", pin_query)
        self.assertIn("created_at", pin_query.split("&")[0])
        self.assertEqual(result["pins_checked"], 2)
        self.assertEqual(result["snapshots_saved"], 2)
        self.assertEqual(len(requested_urls), 2)
        self.assertTrue(all(request.get_header("Authorization") == "Bearer test-token"
                            for request in requested_urls))
        saved_pin_ids = [payload["pin_id"] for table, method, payload, _ in calls
                         if table == "pinterest_pin_analytics" and method == "POST"]
        self.assertEqual(saved_pin_ids, ["manual-pin", "api-pin"])


    def test_api_sync_preserves_manual_snapshot_for_the_same_date_range(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "manual-pin", "pinterest_pin_id": "123456789"}]
            if table == "pinterest_pin_analytics" and method == "GET":
                return [{"id": "manual-snapshot", "metrics": {"jrc_source": "manual"}}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "get_pinterest_analytics_access_token", return_value="test-token"), \
             patch.object(worker, "fetch_pinterest_pin_analytics", return_value={"IMPRESSION": 100}):
            result = worker.sync_pinterest_pin_analytics()

        self.assertEqual(result["manual_snapshots_preserved"], 1)
        self.assertEqual(result["snapshots_saved"], 0)
        self.assertFalse(any(table == "pinterest_pin_analytics" and method == "POST"
                             for table, method, _, _ in calls))


class ManualPinAnalyticsTaskTests(unittest.TestCase):
    def test_manual_metrics_are_saved_only_for_the_matching_published_pin(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-row-1", "pinterest_pin_id": "123456789", "status": "manual_published"}]
            if table == "pinterest_pin_analytics" and method == "GET":
                return []
            return [{"id": "saved"}] if method == "POST" else [{"id": "task-1"}]

        task = {
            "id": "task-1",
            "input": {
                "pin_id": "pin-row-1",
                "pinterest_pin_id": "123456789",
                "period_start": "2026-12-01",
                "period_end": "2026-12-21",
                "metrics": {"impressions": 1200, "saves": 32, "outbound_clicks": 18, "pin_clicks": 70},
            },
        }
        with patch.object(worker, "db", side_effect=fake_db), patch.object(worker, "log"):
            worker.process_manual_pin_analytics(task)

        saved = next(payload for table, method, payload, _ in calls
                     if table == "pinterest_pin_analytics" and method == "POST")
        self.assertEqual(saved["metrics"]["jrc_source"], "manual")
        self.assertEqual(saved["metrics"]["all"]["summary_metrics"]["OUTBOUND_CLICK"], 18)
        completion = next(payload for table, method, payload, _ in calls
                          if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(completion["status"], "completed")
        self.assertEqual(completion["result"]["source"], "manual")

    def test_manual_metrics_reject_a_pin_id_that_does_not_match_the_published_record(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-row-1", "pinterest_pin_id": "987654321", "status": "manual_published"}]
            return [{"id": "task-1"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), patch.object(worker, "log"):
            worker.process_manual_pin_analytics({
                "id": "task-1",
                "input": {
                    "pin_id": "pin-row-1", "pinterest_pin_id": "123456789",
                    "period_start": "2026-12-01", "period_end": "2026-12-21",
                    "metrics": {"impressions": 1},
                },
            })
        self.assertFalse(any(table == "pinterest_pin_analytics" and method == "POST"
                             for table, method, _, _ in calls))
        failure = next(payload for table, method, payload, _ in calls
                       if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(failure["status"], "failed")
        self.assertIn("does not match", failure["error_message"])

    def test_manual_metrics_reject_negative_and_fractional_counts(self):
        for amount in (-1, 1.5):
            calls = []
            def fake_db(table, method="GET", payload=None, query=""):
                calls.append((table, method, payload, query))
                return [{"id": "task-1", "pinterest_pin_id": "123456789", "status": "manual_published"}] if table == "pinterest_pins" and method == "GET" else [{"id": "task-1"}] if method == "PATCH" else []
            with patch.object(worker, "db", side_effect=fake_db), patch.object(worker, "log"):
                worker.process_manual_pin_analytics({
                    "id": "task-1",
                    "input": {
                        "pin_id": "pin-row-1", "pinterest_pin_id": "123456789",
                        "period_start": "2026-12-01", "period_end": "2026-12-21",
                        "metrics": {"impressions": amount},
                    },
                })
            self.assertFalse(any(table == "pinterest_pin_analytics" and method == "POST"
                                 for table, method, _, _ in calls))




class ManualPinAnalyticsDispatchTests(unittest.TestCase):
    def test_worker_dispatches_manual_analytics_tasks_without_pinterest_oauth(self):
        task = {"id": "manual-task", "task_type": "manual_pin_analytics", "input": {}}
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_tasks" and method == "GET" and "task_type=in.(" in query:
                self.assertIn("manual_pin_analytics", query)
                return [task]
            if table == "agent_tasks" and method == "PATCH":
                return [{"id": "manual-task"}]
            return []
        with patch.dict("os.environ", {"JRC_PIN_RENDER_ENABLED": "false"}, clear=True), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "process_manual_pin_analytics") as process:
            worked = worker.run_once()
        self.assertTrue(worked)
        process.assert_called_once_with(task)

    def test_manual_metrics_do_not_overwrite_existing_api_snapshot(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "pinterest_pins" and method == "GET":
                return [{"id": "pin-row-1", "pinterest_pin_id": "123456789", "status": "published"}]
            if table == "pinterest_pin_analytics" and method == "GET":
                return [{"id": "api-snapshot", "metrics": {"all": {"summary_metrics": {"IMPRESSION": 50}}}}]
            return [{"id": "task-1"}] if method == "PATCH" else []
        with patch.object(worker, "db", side_effect=fake_db), patch.object(worker, "log"):
            worker.process_manual_pin_analytics({
                "id": "task-1",
                "input": {
                    "pin_id": "pin-row-1", "pinterest_pin_id": "123456789",
                    "period_start": "2026-12-01", "period_end": "2026-12-21",
                    "metrics": {"impressions": 1},
                },
            })
        self.assertFalse(any(table == "pinterest_pin_analytics" and method == "POST"
                             for table, method, _, _ in calls))
        failure = next(payload for table, method, payload, _ in calls
                       if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(failure["status"], "failed")
        self.assertIn("API-synced snapshot already exists", failure["error_message"])


if __name__ == "__main__":
    unittest.main()
