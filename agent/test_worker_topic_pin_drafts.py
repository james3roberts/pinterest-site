import unittest
from unittest.mock import patch

import worker


class PinterestTopicPinDraftTests(unittest.TestCase):
    def test_approved_opportunity_creates_informational_pins_linked_to_generated_guide(self):
        inserted = []
        image_updates = []
        task_updates = []
        render_tasks = []

        feedback = [{
            "reason_category": "Text is hard to read or poorly arranged",
            "reason_notes": "Shorter descriptions are easier to scan.",
            "opportunity_title_snapshot": "Before You Choose Dog Beds",
            "niche_snapshot": "Dog Beds & Pet Comfort",
        }]

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "approved", "score": 82, "evidence": [],
                }]
            if table == "articles" and method == "GET":
                return []
            if table == "articles" and method == "POST":
                return [{"id": "article-1", "slug": "dog-beds-guide-opportun", "status": "published"}]
            if table == "agent_decision_feedback" and method == "GET":
                return feedback
            if table == "pinterest_pins" and method == "GET":
                if query.startswith("select=id&opportunity_id="):
                    return [{"id": row.get("id")} for row in inserted]
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{"id": f"pin-{index}"} for index, _ in enumerate(payload)]
            if table == "pinterest_pins" and method == "PATCH" and payload and "image_url" in payload:
                image_updates.append(payload)
                return [{"id": "updated"}]
            if table == "agent_tasks" and method == "GET":
                return []
            if table == "agent_tasks" and method == "POST":
                render_tasks.append(payload)
                return [{"id": "render-task"}]
            if table == "agent_tasks" and method == "PATCH":
                task_updates.append(payload)
            return [{"id": "ok"}]

        drafts = [
            {"title": "Before You Choose Dog Beds: 3 Things to Think About",
             "description": "Compare pet size, support, and cleaning.",
             "creative_angle": "Quick reference", "pin_type": "informational", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Dog Beds & Pet Comfort"},
            {"title": "A Simple Dog Beds Checklist to Save for Later",
             "description": "Compare dimensions, support, covers, and materials.",
             "creative_angle": "Planning checklist", "pin_type": "informational", "status": "draft",
             "destination_url": None, "keywords": ["dog beds"], "agent_generated": True,
             "board_name": "Dog Beds & Pet Comfort"},
        ]
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "build_daily_topic_pin_drafts", return_value=drafts) as build, \
             patch.object(worker, "remaining_informational_pin_budget", return_value=3), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2), \
             patch.object(worker, "upload_pin_asset") as upload:
            worker.process_topic_pin_drafts({
                "id": "task-1",
                "input": {"opportunity_id": "opportunity-1", "daily_target": 2},
            })

        self.assertEqual(len(inserted), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in inserted))
        self.assertIn("Before You Choose", inserted[0]["title"])
        self.assertEqual(build.call_args.args[0], "Dog Beds")
        self.assertEqual(build.call_args.kwargs["max_drafts"], 2)
        self.assertEqual(build.call_args.kwargs["feedback"], feedback)
        self.assertTrue(all(row["destination_url"] == "https://jrc-pin-site.netlify.app/guides/dog-beds-guide-opportun" for row in inserted))
        self.assertTrue(all(row["article_id"] == "article-1" for row in inserted))
        self.assertTrue(all(row["image_url"] is None for row in inserted))
        self.assertTrue(all(row["opportunity_id"] == "opportunity-1" for row in inserted))
        upload.assert_not_called()
        self.assertEqual(image_updates, [])
        self.assertEqual(len(render_tasks), 1)
        self.assertEqual(render_tasks[0]["task_type"], "pin_render")
        self.assertEqual(render_tasks[0]["input"]["opportunity_id"], "opportunity-1")
        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["pin_drafts_present"], 2)
        self.assertEqual(task_updates[-1]["result"]["rejection_feedback_count"], 1)
        self.assertEqual(task_updates[-1]["result"]["rejection_feedback_categories"], ["Text is hard to read or poorly arranged"])
        self.assertTrue(task_updates[-1]["result"]["feedback_applied"])
        self.assertIn("automatically published JRC buying guide", task_updates[-1]["result"]["destination_policy"])
        self.assertIn("No retailer or affiliate links", task_updates[-1]["result"]["destination_policy"])

    def test_queued_topic_task_rechecks_informational_budget_before_creating_drafts(self):
        inserted = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "opportunity-1", "opportunity_title": "Dog Beds",
                         "niche": "pets", "status": "approved", "score": 82, "evidence": []}]
            if table == "articles" and method == "GET":
                return []
            if table == "articles" and method == "POST":
                return [{"id": "article-1", "slug": "dog-beds-guide-opportun", "status": "published"}]
            if table == "agent_decision_feedback" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "GET":
                return []
            if table == "pinterest_pins" and method == "POST":
                inserted.extend(payload)
                return [{"id": f"pin-{index}"} for index, _ in enumerate(payload)]
            return [{"id": "ok"}]

        drafts = [
            {"title": f"Dog Beds checklist {index}", "description": "Compare useful features.",
             "creative_angle": "Feature comparison", "pin_type": "informational",
             "status": "draft", "keywords": ["dog beds"], "agent_generated": True}
            for index in range(3)
        ]
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=1), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2), \
             patch.object(worker, "build_daily_topic_pin_drafts", return_value=drafts), \
             patch.object(worker, "upload_pin_asset", return_value="https://example.test/pin.png"):
            worker.process_topic_pin_drafts({
                "id": "task-1",
                "input": {"opportunity_id": "opportunity-1", "daily_target": 5},
            })

        self.assertEqual(len(inserted), 1)
        self.assertEqual(inserted[0]["pin_type"], "informational")
        self.assertEqual(inserted[0]["destination_url"], "https://jrc-pin-site.netlify.app/guides/dog-beds-guide-opportun")
        self.assertEqual(inserted[0]["article_id"], "article-1")

    def test_topic_at_lifetime_cap_is_not_given_another_batch(self):
        task_updates = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{"id": "opportunity-1", "opportunity_title": "Dog Beds",
                         "niche": "pets", "status": "approved", "score": 82, "evidence": []}]
            if table == "articles" and method == "GET": return []
            if table == "articles" and method == "POST":
                return [{"id": "article-1", "slug": "dog-beds-guide-opportun", "status": "published"}]
            if table == "agent_decision_feedback" and method == "GET": return []
            if table == "pinterest_pins" and method == "GET":
                if "agent_generated=eq.true" in query and "pin_type=eq.commercial" not in query:
                    return [{"id": f"pin-{index}", "title": f"Existing {index}", "status": "draft"} for index in range(25)]
                return []
            if table == "agent_tasks" and method == "PATCH": task_updates.append(payload)
            if table == "pinterest_pins" and method == "POST":
                self.fail("A topic at its lifetime cap must not create more Pins")
            return [{"id": "ok"}]

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "topic_pin_limit", return_value=25), \
             patch.object(worker, "remaining_informational_pin_budget", return_value=10), \
             patch.object(worker, "ensure_board_setting", return_value={"board_name": "Dog Beds & Pet Comfort", "daily_target": 2}), \
             patch.object(worker, "remaining_board_daily_pin_budget", return_value=2), \
             patch.object(worker, "build_daily_topic_pin_drafts", return_value=[]) as build, \
             patch.object(worker, "upload_pin_asset") as upload:
            worker.process_topic_pin_drafts({"id": "task-1", "input": {"opportunity_id": "opportunity-1", "daily_target": 2}})

        build.assert_called_once()
        self.assertEqual(build.call_args.kwargs["max_drafts"], 0)
        upload.assert_not_called()
        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["topic_pin_capacity_remaining_before_batch"], 0)

    def test_legacy_topic_repair_only_matches_unpublished_save_first_search_drafts(self):
        legacy = {
            "status": "draft", "pin_type": "commercial", "agent_generated": True,
            "creative_angle": "Quick reference — Dog Beds",
            "destination_url": "https://www.amazon.com/s?k=Dog+Beds",
        }
        self.assertTrue(worker.is_legacy_mislabeled_topic_draft(legacy))
        protected = [
            {**legacy, "status": "ready"},
            {**legacy, "agent_generated": False},
            {**legacy, "destination_url": "https://www.amazon.com/dp/B000000000"},
            {**legacy, "creative_angle": "Buying checklist"},
        ]
        self.assertFalse(worker.is_legacy_mislabeled_topic_draft({**legacy, "destination_url": None}))
        for pin in protected:
            with self.subTest(pin=pin):
                self.assertFalse(worker.is_legacy_mislabeled_topic_draft(pin))

    def test_upload_pin_asset_uses_original_art_when_openverse_is_unavailable(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b""
        media_writes = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{"opportunity_title": "Dog beds"}]
            if table == "media_assets" and method == "GET":
                return []
            if table == "media_assets" and method == "POST":
                media_writes.append(payload)
                return [{"id": "media-1"}]
            return []

        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
        }, clear=False), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "find_openverse_photo", side_effect=RuntimeError("HTTP 429")), \
             patch.object(worker, "render_pin_png", return_value=b"png") as render, \
             patch.object(worker.urllib.request, "urlopen", return_value=response):
            result = worker.upload_pin_asset(
                "opportunity-1", {"id": "pin-1", "title": "Dog beds checklist"}, variant=2,
            )

        self.assertTrue(result.endswith("/opportunity-1/pin-1.png"))
        self.assertEqual(render.call_args.args[-1], b"")
        self.assertIn("JRC Finds original Pin artwork v3:", media_writes[0]["alt_text"])

    def test_upload_pin_asset_can_use_explicitly_enabled_photo_variant(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
        }, clear=False), \
             patch.object(worker, "db", side_effect=[
                 [{"product_title": "dog beds"}],
                 [{"alt_text": "Photo: Used by Creator (CC0; license); source https://example.test/used; image https://cdn.example.test/used.jpg"}],
                 [], [{"id": "media-1"}],
             ]), \
             patch.object(worker, "find_openverse_photo", return_value={
                 "content": b"photo", "title": "Dog on pet bed", "creator": "Creator",
                 "license": "CC0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                 "image_url": "https://cdn.example.test/dog-bed.jpg",
                 "source_url": "https://example.test/photo",
             }) as photo_search, \
             patch.object(worker, "render_pin_png", return_value=b"png"), \
             patch.object(worker.urllib.request, "urlopen", return_value=response):
            result = worker.upload_pin_asset(
                "candidate-1", {"id": "pin-1", "title": "Dog beds checklist"},
                variant=3, allow_photo=True,
            )

        self.assertTrue(result.endswith("/candidate-1/pin-1.png"))
        photo_search.assert_called_once_with("dog beds", variant=3, exclude_urls=["https://example.test/used", "https://cdn.example.test/used.jpg"])

    def test_unapproved_opportunity_does_not_create_pins(self):
        writes = []

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                return [{
                    "id": "opportunity-1", "opportunity_title": "Dog Beds",
                    "niche": "pets", "status": "discovered", "score": 82, "evidence": [],
                }]
            writes.append((table, method, payload))
            return [{"id": "ok"}]

        with patch.object(worker, "db", side_effect=fake_db):
            worker.process_topic_pin_drafts({
                "id": "task-1", "input": {"opportunity_id": "opportunity-1"},
            })
        self.assertFalse(any(table == "pinterest_pins" and method == "POST"
                             for table, method, _ in writes))


    def test_queued_topic_task_is_skipped_when_its_product_family_is_at_cap(self):
        task_updates = []
        opportunities = [
            {"id": "men", "opportunity_title": "Socks for men", "niche": "Footwear", "score": 90, "status": "approved"},
            {"id": "plantar", "opportunity_title": "Socks for plantar fasciitis", "niche": "Footwear", "score": 80, "status": "approved"},
            {"id": "dog", "opportunity_title": "Orthopedic dog beds", "niche": "Pets", "score": 70, "status": "approved"},
        ]
        family_pins = [
            {"id": f"pin-{index}", "opportunity_id": "men" if index < 13 else "plantar"}
            for index in range(25)
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                if "id=eq.plantar" in query:
                    return [opportunities[1]]
                if "status=in.(discovered,approved)" in query:
                    return opportunities
            if table == "pinterest_pins" and method == "GET" and "opportunity_id=in." in query:
                return family_pins
            if table == "agent_tasks" and method == "PATCH":
                task_updates.append(payload)
            if table == "pinterest_pins" and method == "POST":
                self.fail("A queued task must not exceed the product-family cap")
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "topic_pin_limit", return_value=25), \
             patch.object(worker, "build_daily_topic_pin_drafts") as build, \
             patch.object(worker, "upload_pin_asset") as upload:
            worker.process_topic_pin_drafts({
                "id": "task-family-cap",
                "input": {"opportunity_id": "plantar", "daily_target": 2},
            })

        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["skip_reason"], "product_family_pin_limit_reached")
        self.assertEqual(task_updates[-1]["result"]["family_pin_count"], 25)
        build.assert_not_called()
        upload.assert_not_called()


    def test_queued_topic_variant_is_skipped_when_another_variant_owns_family(self):
        task_updates = []
        opportunities = [
            {"id": "men", "opportunity_title": "Socks for men", "niche": "Footwear", "score": 90, "status": "approved"},
            {"id": "plantar", "opportunity_title": "Socks for plantar fasciitis", "niche": "Footwear", "score": 80, "status": "approved"},
            {"id": "dog", "opportunity_title": "Orthopedic dog beds", "niche": "Pets", "score": 70, "status": "approved"},
        ]

        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities" and method == "GET":
                if "id=eq.plantar" in query:
                    return [opportunities[1]]
                if "status=in.(discovered,approved)" in query:
                    return opportunities
            if table == "pinterest_pins" and method == "GET" and "opportunity_id=in." in query:
                return []
            if table == "agent_tasks" and method == "PATCH":
                task_updates.append(payload)
            if table == "pinterest_pins" and method == "POST":
                self.fail("A lower-ranked variant must not start a second topic batch")
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "topic_pin_limit", return_value=25), \
             patch.object(worker, "build_daily_topic_pin_drafts") as build, \
             patch.object(worker, "upload_pin_asset") as upload:
            worker.process_topic_pin_drafts({
                "id": "task-family-owner",
                "input": {"opportunity_id": "plantar", "daily_target": 2},
            })

        self.assertEqual(task_updates[-1]["status"], "completed")
        self.assertEqual(task_updates[-1]["result"]["skip_reason"], "another_topic_owns_product_family")
        self.assertEqual(task_updates[-1]["result"]["family_owner_opportunity_id"], "men")
        build.assert_not_called()
        upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()

class OpportunityGuideRecoveryTests(unittest.TestCase):
    def test_backfills_missing_guide_for_approved_unmodified_draft(self):
        from unittest.mock import patch
        pins = [{
            "id": "pin-1", "opportunity_id": "opp-1", "article_id": None,
            "destination_url": None, "manual_upload_copied_at": None,
            "daily_slot": "informational", "pin_type": None,
        }]
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities":
                return [{"id": "opp-1", "opportunity_title": "Garden Storage", "status": "approved"}]
            if table == "pinterest_pins" and method == "PATCH":
                writes.append((payload, query))
                return [{"id": "pin-1"}]
            return []
        with patch.object(worker, "db_all", return_value=pins), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_opportunity_guide", return_value={"id": "guide-1", "slug": "garden-storage-guide"}):
            result = worker.ensure_missing_opportunity_guide_links()
        self.assertEqual(result["pins_repaired"], 1)
        self.assertEqual(writes[0][0]["article_id"], "guide-1")
        self.assertEqual(writes[0][0]["destination_url"], "https://jrc-pin-site.netlify.app/guides/garden-storage-guide")
        self.assertIn("manual_upload_copied_at=is.null", writes[0][1])

    def test_skips_already_valid_published_guide_links(self):
        pins = [{
            "id": "pin-valid", "opportunity_id": "opp-1", "article_id": "guide-1",
            "destination_url": worker.jrc_guide_url("garden-guide"),
            "manual_upload_copied_at": None, "daily_slot": "informational",
        }]
        guides = [{"id": "guide-1", "slug": "garden-guide", "status": "published"}]
        with patch.object(worker, "db_all", side_effect=[pins, guides]), patch.object(worker, "db") as db_call:
            result = worker.ensure_missing_opportunity_guide_links()
        self.assertEqual(result["opportunities_checked"], 0)
        self.assertEqual(result["pins_repaired"], 0)
        db_call.assert_not_called()

    def test_does_not_overwrite_custom_destinations_or_manually_copied_pins(self):
        pins = [
            {"id": "pin-custom", "opportunity_id": "opp-1", "destination_url": "https://example.com/custom", "manual_upload_copied_at": None, "daily_slot": "informational"},
            {"id": "pin-copied", "opportunity_id": "opp-2", "destination_url": None, "manual_upload_copied_at": "2026-12-22T00:00:00Z", "daily_slot": "informational"},
        ]
        with patch.object(worker, "db_all", return_value=pins), patch.object(worker, "db") as db_call:
            result = worker.ensure_missing_opportunity_guide_links()
        self.assertEqual(result["opportunities_checked"], 0)
        self.assertEqual(result["pins_repaired"], 0)
        db_call.assert_not_called()



    def test_recovers_legacy_informational_slot_even_when_pin_type_is_unset(self):
        from unittest.mock import patch
        pins = [{
            "id": "pin-legacy", "opportunity_id": "opp-legacy", "article_id": None,
            "destination_url": None, "manual_upload_copied_at": None,
            "daily_slot": "informational", "pin_type": None,
        }]
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "agent_opportunities":
                return [{"id": "opp-legacy", "opportunity_title": "Food Storage", "status": "approved"}]
            if table == "pinterest_pins" and method == "PATCH":
                writes.append((payload, query))
                return [{"id": "pin-legacy"}]
            return []
        with patch.object(worker, "db_all", return_value=pins), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_opportunity_guide", return_value={"id": "guide-legacy", "slug": "food-storage-guide"}):
            result = worker.ensure_missing_opportunity_guide_links()
        self.assertEqual(result["pins_repaired"], 1)
        self.assertEqual(result["informational_drafts_missing_guides"], 1)

    def test_reuses_existing_published_guide_when_opportunity_is_no_longer_approved(self):
        from unittest.mock import patch
        pins = [{
            "id": "pin-old", "opportunity_id": "opp-old", "article_id": None,
            "destination_url": None, "manual_upload_copied_at": None,
            "daily_slot": "informational", "pin_type": "informational",
        }]
        guides = [{
            "id": "guide-old", "slug": "old-market-guide", "status": "published",
            "opportunity_id": "opp-old",
        }]
        writes = []
        def fake_db(table, method="GET", payload=None, query=""):
            if table == "pinterest_pins" and method == "PATCH":
                writes.append(payload)
                return [{"id": "pin-old"}]
            if table == "agent_opportunities":
                self.fail("An existing published guide should not require opportunity approval")
            return []
        with patch.object(worker, "db_all", side_effect=[pins, guides]), \
             patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "ensure_opportunity_guide") as create_guide:
            result = worker.ensure_missing_opportunity_guide_links()
        self.assertEqual(result["pins_repaired"], 1)
        self.assertEqual(writes[0]["article_id"], "guide-old")
        create_guide.assert_not_called()
