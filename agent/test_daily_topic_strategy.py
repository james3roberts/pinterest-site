import unittest

from daily_topic_strategy import choose_active_topics, normalize_market_family


class LatestPinterestAnalyticsSnapshotTests(unittest.TestCase):
    def test_uses_latest_cumulative_snapshot_per_pin_not_sum_of_daily_snapshots(self):
        opportunities = [{
            "id": "topic-1",
            "opportunity_title": "Insulated lunch bags",
            "niche": "Kitchen",
            "status": "approved",
            "score": 40,
        }]
        pins = [{"id": "pin-1", "opportunity_id": "topic-1"}]
        analytics = [
            {
                "pin_id": "pin-1",
                "period_end": "2026-12-12",
                "metrics": {
                    "IMPRESSION": 1200,
                    "SAVE": 20,
                    "OUTBOUND_CLICK": 14,
                    "PIN_CLICK": 30,
                },
            },
            {
                "pin_id": "pin-1",
                "period_end": "2026-12-13",
                "metrics": {
                    "IMPRESSION": 150,
                    "SAVE": 2,
                    "OUTBOUND_CLICK": 1,
                    "PIN_CLICK": 4,
                },
            },
            {
                "pin_id": "pin-1",
                "period_end": "2026-12-14",
                "metrics": {
                    "IMPRESSION": 180,
                    "SAVE": 3,
                    "OUTBOUND_CLICK": 2,
                    "PIN_CLICK": 5,
                },
            },
        ]

        result = choose_active_topics(opportunities, pins, analytics)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["performance"]["impressions"], 180)
        self.assertEqual(result[0]["performance"]["saves"], 3)
        self.assertEqual(result[0]["performance"]["outbound_clicks"], 2)
        self.assertEqual(result[0]["performance"]["pin_clicks"], 5)

    def test_latest_snapshot_is_selected_independently_for_each_pin(self):
        opportunities = [{
            "id": "topic-1",
            "opportunity_title": "Travel organizers",
            "niche": "Travel",
            "status": "approved",
            "score": 30,
        }]
        pins = [
            {"id": "pin-1", "opportunity_id": "topic-1"},
            {"id": "pin-2", "opportunity_id": "topic-1"},
        ]
        analytics = [
            {"pin_id": "pin-1", "period_end": "2026-12-13",
             "metrics": {"OUTBOUND_CLICK": 8}},
            {"pin_id": "pin-1", "period_end": "2026-12-14",
             "metrics": {"OUTBOUND_CLICK": 2}},
            {"pin_id": "pin-2", "period_end": "2026-12-14",
             "metrics": {"OUTBOUND_CLICK": 3}},
        ]

        result = choose_active_topics(opportunities, pins, analytics)

        self.assertEqual(result[0]["performance"]["outbound_clicks"], 5)


    def test_keeps_near_duplicate_audience_and_condition_variants_for_calendar_spacing(self):
        opportunities = [
            {"id": "men", "opportunity_title": "Walking shoes for men", "niche": "Footwear", "status": "approved", "score": 100},
            {"id": "seniors", "opportunity_title": "Walking shoes for seniors", "niche": "Footwear", "status": "approved", "score": 99},
            {"id": "plantar", "opportunity_title": "Walking shoes for plantar fasciitis", "niche": "Footwear", "status": "approved", "score": 98},
            {"id": "beds", "opportunity_title": "Orthopedic dog beds", "niche": "Pets", "status": "approved", "score": 90},
        ]

        result = choose_active_topics(opportunities, [], [])

        self.assertEqual([row["id"] for row in result], ["men", "seniors", "plantar", "beds"])

    def test_keeps_distinct_gift_audiences_and_product_types(self):
        opportunities = [
            {"id": "men", "opportunity_title": "Gift ideas for men", "niche": "Gifts", "status": "approved", "score": 100},
            {"id": "women", "opportunity_title": "Gift ideas for women", "niche": "Gifts", "status": "approved", "score": 99},
            {"id": "organizers", "opportunity_title": "Travel jewelry organizers", "niche": "Travel", "status": "approved", "score": 98},
        ]

        result = choose_active_topics(opportunities, [], [])

        self.assertEqual([row["id"] for row in result], ["men", "women", "organizers"])


    def test_default_rotation_includes_up_to_five_hundred_discovered_markets(self):
        opportunities = [
            {"id": f"topic-{index}", "opportunity_title": f"Consumer product market {index}",
             "niche": "Everyday Finds", "status": "discovered", "score": 100 - index / 1000}
            for index in range(600)
        ]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual(len(result), 500)
        self.assertEqual(result[0]["id"], "topic-0")
        self.assertEqual(result[-1]["id"], "topic-499")

    def test_keeps_distinct_audience_and_use_case_variants_for_calendar_spacing(self):
        opportunities = [
            {"id": "shoes", "opportunity_title": "Walking shoes for men", "niche": "Footwear", "status": "approved", "score": 80},
            {"id": "seniors", "opportunity_title": "Walking shoes for seniors", "niche": "Footwear", "status": "approved", "score": 79},
            {"id": "wide", "opportunity_title": "Wide width walking shoes", "niche": "Footwear", "status": "approved", "score": 78},
        ]
        result = choose_active_topics(opportunities, [], [], max_topics=20)
        self.assertEqual({item["id"] for item in result}, {"shoes", "seniors", "wide"})


    def test_high_impression_market_without_saves_gets_a_retest_instead_of_exclusion(self):
        opportunities = [{
            "id": "quiet-market", "opportunity_title": "Reusable food storage bags",
            "niche": "Kitchen", "status": "approved", "score": 70,
        }]
        pins = [{"id": "pin-quiet", "opportunity_id": "quiet-market"}]
        analytics = [{
            "pin_id": "pin-quiet", "period_end": "2026-12-19",
            "metrics": {"IMPRESSION": 1800, "SAVE": 0, "OUTBOUND_CLICK": 0},
        }]

        result = choose_active_topics(opportunities, pins, analytics)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "quiet-market")
        self.assertEqual(result[0]["daily_target"], 1)
        self.assertEqual(result[0]["engagement_status"], "low_engagement_retest")
        self.assertLess(result[0]["combined_score"], result[0]["base_score"])

    def test_declining_market_is_classified_as_fading(self):
        opportunities = [{
            "id": "fading", "opportunity_title": "Old product trend",
            "niche": "Home", "status": "approved", "score": 90,
            "last_seen_at": "2026-12-19T00:00:00+00:00",
            "score_explanation": {
                "trend_direction": "declining",
                "trend_series_points": 8,
                "trend_acceleration": "decelerating",
            },
        }]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual(result[0]["market_stage"], "fading")
        self.assertEqual(result[0]["daily_target"], 0)

    def test_accelerating_market_gets_early_entry_priority(self):
        opportunities = [{
            "id": "rising", "opportunity_title": "New product trend",
            "niche": "Everyday Finds", "status": "discovered", "score": 50,
            "last_seen_at": "2026-12-19T00:00:00+00:00",
            "score_explanation": {
                "trend_direction": "rising",
                "trend_series_points": 8,
                "trend_acceleration": "accelerating",
            },
        }]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual(result[0]["market_stage"], "accelerating")
        self.assertGreater(result[0]["combined_score"], result[0]["base_score"])

    def test_markets_without_recent_observations_are_removed_from_auto_rotation(self):
        opportunities = [{
            "id": "stale", "opportunity_title": "Stale product trend",
            "niche": "Everyday Finds", "status": "approved", "score": 100,
            "last_seen_at": "2026-09-01T00:00:00+00:00",
        }, {
            "id": "fresh", "opportunity_title": "Fresh product trend",
            "niche": "Everyday Finds", "status": "approved", "score": 50,
            "last_seen_at": "2026-12-19T00:00:00+00:00",
        }]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual([row["id"] for row in result], ["fresh"])


    def test_automatic_rotation_groups_gift_budget_variants(self):
        opportunities = [
            {"id": "cheap", "opportunity_title": "Best gift ideas under 250", "niche": "Gifts", "status": "approved", "score": 100},
            {"id": "expensive", "opportunity_title": "Best gift ideas under 1500", "niche": "Gifts", "status": "approved", "score": 99},
            {"id": "compost", "opportunity_title": "Best compost bins", "niche": "Garden", "status": "approved", "score": 90},
        ]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertEqual([row["id"] for row in result], ["cheap", "compost"])

    def test_automatic_rotation_groups_sock_audience_and_condition_variants(self):
        opportunities = [
            {"id": "men", "opportunity_title": "Common socks for men", "niche": "Footwear", "status": "approved", "score": 100},
            {"id": "plantar", "opportunity_title": "Socks for plantar fasciitis", "niche": "Footwear", "status": "approved", "score": 99},
            {"id": "sweaty", "opportunity_title": "Socks for sweaty feet", "niche": "Footwear", "status": "approved", "score": 98},
            {"id": "dog", "opportunity_title": "Orthopedic dog beds", "niche": "Pets", "status": "approved", "score": 90},
        ]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertEqual([row["id"] for row in result], ["men", "dog"])

    def test_automatic_rotation_counts_existing_pins_across_all_family_variants(self):
        opportunities = [
            {"id": "men", "opportunity_title": "Socks for men", "niche": "Footwear", "status": "approved", "score": 100},
            {"id": "plantar", "opportunity_title": "Socks for plantar fasciitis", "niche": "Footwear", "status": "approved", "score": 99},
            {"id": "dog", "opportunity_title": "Orthopedic dog beds", "niche": "Pets", "status": "approved", "score": 90},
        ]
        pins = [{"id": f"p-{i}", "opportunity_id": "men" if i < 13 else "plantar"} for i in range(25)]
        result = choose_active_topics(opportunities, pins, [], family_pin_limit=25)
        self.assertEqual([row["id"] for row in result], ["dog"])

    def test_unknown_markets_are_held_out_of_automatic_rotation(self):
        opportunities = [
            {"id": "a", "opportunity_title": "Unique market alpha", "niche": "Other", "status": "approved", "score": 100},
            {"id": "b", "opportunity_title": "Unique market beta", "niche": "Other", "status": "approved", "score": 99},
        ]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertEqual(result, [])

    def test_unclassified_market_cannot_bypass_family_cap(self):
        opportunities = [
            {"id": "known", "opportunity_title": "Winter gloves for women", "niche": "Outdoor", "status": "approved", "score": 100},
            {"id": "unknown", "opportunity_title": "Unique market alpha", "niche": "Other", "status": "approved", "score": 99},
        ]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertEqual([row["id"] for row in result], ["known"])


    def test_family_lifetime_cap_includes_pins_from_closed_opportunities(self):
        active = [{
            "id": "current", "opportunity_title": "Socks for men",
            "niche": "Footwear", "status": "approved", "score": 90,
        }]
        historical = [
            {"id": "current", "opportunity_title": "Socks for men", "niche": "Footwear"},
            {"id": "closed", "opportunity_title": "Socks for plantar fasciitis", "niche": "Footwear"},
        ]
        pins = [
            {"id": f"p-{i}", "opportunity_id": "closed"}
            for i in range(25)
        ]
        result = choose_active_topics(
            active, pins, [], family_pin_limit=25,
            family_opportunities=historical,
        )
        self.assertEqual(result, [])

    def test_market_family_variants_collapse_as_expected(self):
        cases = [
            ("best gifts for women under $50", "Toys & Gifts", "gift ideas"),
            ("best gifts for men under $100", "Toys & Gifts", "gift ideas"),
            ("best winter gloves for construction workers", "Outdoor & Seasonal Gear", "winter gloves"),
            ("best winter gloves for toddlers", "Outdoor & Seasonal Gear", "winter gloves"),
            ("best water filters for well water", "Food & Drink Accessories", "water filters"),
            ("best water filters for camping", "Outdoor & Seasonal Gear", "water filters"),
            ("best stickers for iMessage", "Arts, Crafts & Hobbies", "stickers"),
            ("best stickers for water bottles", "Arts, Crafts & Hobbies", "stickers"),
            ("best way to wash hair brushes and combs", "Beauty & Personal Care", "hair-brush cleaning"),
            ("best solution for cleaning hair brushes and combs", "Beauty & Personal Care", "hair-brush cleaning"),
            ("best workwear jackets men", "Tools & Workwear", "workwear jackets"),
            ("best travel accessories under $20", "Fitness & Outdoors", "travel accessories"),
            ("best solar lights outdoor", "Outdoor & Seasonal Gear", "solar lights"),
            ("best cookware for glass top stove", "Kitchen & Appliances", "cookware"),
            ("best bathroom organizer under sink", "Organization & Cleaning", "bathroom organizers"),
            ("best wall decoration ideas", "Home & Decor", "wall decor"),
            ("what is the best garden tool brand", "Garden & Outdoor Living", "garden tools"),
            ("best cycling accessories gifts", "Toys & Gifts", "cycling accessories"),
            ("Pet travel carriers", "pets", "pet travel carriers"),
            ("best kids toys black friday deals", "Baby & Kids", "kids toys"),
            ("which book is best for learning stock market", "Books & Learning", "books & learning"),
        ]
        for topic, niche, expected in cases:
            with self.subTest(topic=topic):
                self.assertEqual(normalize_market_family(topic, niche), expected)


if __name__ == "__main__":
    unittest.main()


class PinterestMomentumMarketFamilyTests(unittest.TestCase):
    def test_current_pinterest_click_categories_are_classified_for_rotation(self):
        cases = {
            "Wallets And Card Cases": "wallets & card cases",
            "Glasses And Sunglasses": "eyewear",
            "Food Storage Supplies": "food storage",
            "Home Fragrances": "home fragrance",
            "Keychains": "keychains",
            "Hair Tools": "hair tools",
            "Bags And Luggage": "bags & luggage",
            "Headwear": "headwear",
            "Charms And Pendants": "jewelry & charms",
            "Coffee And Tea Cups": "drinkware",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(normalize_market_family(topic), expected)


class PinterestMomentumPriorityTests(unittest.TestCase):
    def test_positive_pinterest_outbound_click_signal_can_outrank_higher_generic_score(self):
        opportunities = [
            {"id": "autocomplete", "opportunity_title": "Best dog beds washable",
             "niche": "Pets", "status": "approved", "score": 56.8},
            {"id": "pinterest", "opportunity_title": "Best wallets and card cases",
             "niche": "Fashion & Accessories", "status": "approved", "score": 33.2,
             "score_explanation": {
                 "pinterest_category_outbound_click_mom_pct": 28.0,
                 "pinterest_outbound_click_evidence_count": 1,
             }},
        ]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertEqual(result[0]["id"], "pinterest")
        self.assertGreater(result[0]["pinterest_market_adjustment"], 0)

    def test_negative_pinterest_click_momentum_does_not_receive_positive_bonus(self):
        opportunities = [{
            "id": "declining-clicks", "opportunity_title": "Sunglasses",
            "niche": "Fashion", "status": "approved", "score": 40,
            "score_explanation": {
                "pinterest_category_outbound_click_mom_pct": -24.0,
                "pinterest_outbound_click_evidence_count": 1,
            },
        }]
        result = choose_active_topics(opportunities, [], [], family_pin_limit=25)
        self.assertLess(result[0]["pinterest_market_adjustment"], 0)


class MarketOpportunityEligibilityTests(unittest.TestCase):
    def test_selector_rejects_local_geographic_source_and_stale_promo_phrases(self):
        opportunities = [
            {"id": "good", "opportunity_title": "Dog beds", "niche": "Pets", "status": "approved", "score": 50},
            {"id": "local", "opportunity_title": "Baking accessories shop near me", "niche": "Kitchen", "status": "approved", "score": 100},
            {"id": "geo", "opportunity_title": "Best washable dog beds australia", "niche": "Pets", "status": "approved", "score": 99},
            {"id": "source", "opportunity_title": "Best pet toys reviews", "niche": "Pets", "status": "approved", "score": 98},
            {"id": "region", "opportunity_title": "Best compost bins uk", "niche": "Garden", "status": "approved", "score": 97},
            {"id": "promo", "opportunity_title": "Best kids toys black friday deals", "niche": "Kids", "status": "approved", "score": 96},
        ]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual([row["id"] for row in result], ["good"])


class MarketOpportunityEligibilityTests(unittest.TestCase):
    def test_selector_rejects_local_geographic_source_and_stale_promo_phrases(self):
        opportunities = [
            {"id": "good", "opportunity_title": "Dog beds", "niche": "Pets", "status": "approved", "score": 50},
            {"id": "local", "opportunity_title": "Baking accessories shop near me", "niche": "Kitchen", "status": "approved", "score": 100},
            {"id": "geo", "opportunity_title": "Best washable dog beds australia", "niche": "Pets", "status": "approved", "score": 99},
            {"id": "source", "opportunity_title": "Best pet toys reviews", "niche": "Pets", "status": "approved", "score": 98},
            {"id": "region", "opportunity_title": "Best compost bins uk", "niche": "Garden", "status": "approved", "score": 97},
            {"id": "promo", "opportunity_title": "Best kids toys black friday deals", "niche": "Kids", "status": "approved", "score": 96},
        ]
        result = choose_active_topics(opportunities, [], [])
        self.assertEqual([row["id"] for row in result], ["good"])
