import unittest
from content_pipeline import build_daily_topic_pin_drafts, build_informational_pin_drafts, build_pin_drafts, category_checks, clean_topic

class ContentPipelineTests(unittest.TestCase):
    def test_removes_search_prefix_without_inventing_facts(self):
        self.assertEqual(clean_topic("best insulated lunch bags"), "insulated lunch bags")

    def test_default_linked_content_batch_is_five_distinct_drafts(self):
        drafts = build_pin_drafts("best walking shoes")
        self.assertEqual(len(drafts), 5)
        self.assertEqual(len({row["title"] for row in drafts}), 5)
        self.assertTrue(all(row["status"] == "draft" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))
        self.assertTrue(all(row["agent_generated"] for row in drafts))
        self.assertTrue(all(row["board_name"] == "Walking Shoes & Comfort Footwear" for row in drafts))
        self.assertTrue(all(len(row["title"]) <= 100 for row in drafts))
        self.assertTrue(all(len(row["description"]) <= 500 for row in drafts))

    def test_batch_size_can_be_increased_or_capped(self):
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=5)), 5)
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=99)), 5)
        self.assertEqual(len(build_pin_drafts("walking shoes", max_drafts=0)), 1)

    def test_default_informational_batch_is_two_distinct_noncommercial_drafts(self):
        drafts = build_informational_pin_drafts("walking shoes")
        self.assertEqual(len(drafts), 2)
        self.assertEqual(len({row["title"] for row in drafts}), 2)
        self.assertTrue(all(row["pin_type"] == "informational" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))
        self.assertTrue(all(row["status"] == "draft" for row in drafts))
        self.assertTrue(all(row["agent_generated"] for row in drafts))

    def test_informational_batch_can_be_zero_when_account_ratio_is_exhausted(self):
        self.assertEqual(build_informational_pin_drafts("walking shoes", max_drafts=0), [])

    def test_informational_batch_is_capped_at_five(self):
        self.assertEqual(len(build_informational_pin_drafts("walking shoes", max_drafts=5)), 5)
        self.assertEqual(len(build_informational_pin_drafts("walking shoes", max_drafts=20)), 5)

    def test_uses_category_specific_buying_criteria(self):
        bags = " ".join(row["description"] for row in build_pin_drafts("insulated lunch bags", max_drafts=5)).lower()
        shoes = " ".join(row["description"] for row in build_pin_drafts("walking shoes", max_drafts=5)).lower()
        self.assertIn("compartment layout", bags)
        self.assertIn("traction", shoes)
        self.assertNotEqual(category_checks("walking shoes"), category_checks("insulated lunch bags"))


    def test_expanded_consumer_categories_receive_specific_research_checks(self):
        self.assertIn("plant or outdoor use-case fit", category_checks("garden tools"))
        self.assertIn("age and size suitability", category_checks("baby strollers"))
        self.assertIn("vehicle make, model, and year fitment", category_checks("car dashcam"))
        self.assertIn("sport and activity suitability", category_checks("basketball equipment"))
        self.assertIn("instrument and equipment compatibility", category_checks("guitar accessories"))
        self.assertIn("support and cushion construction", category_checks("dog beds"))
        self.assertIn("material safety and construction", category_checks("dog toys"))
        self.assertIn("filtration and water-flow needs", category_checks("aquarium accessories"))
        self.assertIn("packed weight and dimensions", category_checks("camping equipment"))
        self.assertIn("ball size and age suitability", category_checks("soccer balls"))
        self.assertIn("paddle weight and grip", category_checks("pickleball paddles"))


    def test_everyday_replenishment_markets_receive_specific_research_checks(self):
        oral = category_checks("toothpaste and toothbrushes")
        hygiene = category_checks("deodorant and shaving accessories")
        paper = category_checks("paper towels")
        household = category_checks("trash bags and sponges")
        self.assertIn("fluoride and active-ingredient details on the label", oral)
        self.assertIn("brush or replacement-head compatibility", oral)
        self.assertIn("ingredient and fragrance preferences", hygiene)
        self.assertIn("cost per sheet and package quantity", paper)
        self.assertIn("dimensions and capacity for the intended use", household)
        self.assertNotEqual(oral, category_checks("walking shoes"))
        self.assertNotEqual(paper, household)

    def test_disposable_tableware_filters_and_printer_paper_get_precise_checks(self):
        tableware = category_checks("paper plates and napkins")
        napkins = category_checks("paper napkins")
        filters = category_checks("coffee filters")
        printer = category_checks("printer paper")
        self.assertIn("plate and napkin size", tableware)
        self.assertEqual(napkins, tableware)
        self.assertIn("food-contact suitability", " ".join(tableware))
        self.assertIn("basket or brewer size compatibility", filters)
        self.assertIn("cost per filter", " ".join(filters))
        self.assertIn("paper size and printer compatibility", printer)
        self.assertIn("cost per sheet", " ".join(printer))
        self.assertNotEqual(tableware, category_checks("office notebooks"))


    def test_daily_headlines_match_the_actual_consumer_market(self):
        oral = build_daily_topic_pin_drafts(
            "toothpaste", max_drafts=4, production_date="2026-12-20"
        )
        filters = build_daily_topic_pin_drafts(
            "coffee filters", max_drafts=3, production_date="2026-12-20"
        )
        printer = build_daily_topic_pin_drafts(
            "printer paper", max_drafts=3, production_date="2026-12-20"
        )
        self.assertTrue(any("label" in row["title"].lower() for row in oral))
        self.assertTrue(any("brewer" in row["title"].lower() or "coffee maker" in row["title"].lower() for row in filters))
        self.assertTrue(any("printer compatibility" in row["title"].lower() for row in printer))


    def test_daily_headlines_cover_more_everyday_and_hobby_markets(self):
        cases = [
            ("walking shoes", "fit"),
            ("phone accessories", "compatibility"),
            ("power drills", "tool to the job"),
            ("craft supplies", "project"),
            ("basketball gear", "activity"),
            ("camping equipment", "weight"),
            ("baby strollers", "age"),
        ]
        for topic, expected in cases:
            with self.subTest(topic=topic):
                drafts = build_daily_topic_pin_drafts(
                    topic, max_drafts=3, production_date="2026-12-20"
                )
                titles = " ".join(row["title"].lower() for row in drafts)
                self.assertIn(expected, titles)


    def test_daily_headlines_remain_within_pinterest_copy_limits(self):
        for topic in ("paper towels", "dog beds", "car dashcam", "garden tools"):
            drafts = build_daily_topic_pin_drafts(
                topic, max_drafts=10, production_date="2026-12-20"
            )
            self.assertTrue(all(len(row["title"]) <= 100 for row in drafts))
            self.assertTrue(all(len(row["description"]) <= 500 for row in drafts))
            self.assertEqual(len({row["title"] for row in drafts}), len(drafts))

    def test_daily_topic_batch_supports_ten_distinct_drafts(self):
        drafts = build_daily_topic_pin_drafts(
            "walking shoes",
            related_searches=[
                "wide walking shoes", "waterproof walking shoes", "walking shoes for travel"
            ],
            max_drafts=10,
            production_date="2026-12-20",
        )
        self.assertEqual(len(drafts), 10)
        self.assertEqual(len({row["title"] for row in drafts}), 10)
        self.assertTrue(all(row["pin_type"] == "informational" for row in drafts))
        self.assertTrue(all(row["destination_url"] is None for row in drafts))

    def test_pin_rejection_feedback_shortens_copy_and_prioritizes_stronger_titles(self):
        feedback = [
            {"reason_category": "Text is hard to read or poorly arranged"},
            {"reason_category": "Title or description is weak"},
        ]
        drafts = build_daily_topic_pin_drafts(
            "dog beds", related_searches=["orthopedic dog beds"],
            max_drafts=3, production_date="2026-12-19", feedback=feedback,
        )
        self.assertTrue(all(len(row["description"]) <= 175 for row in drafts))
        self.assertTrue(drafts[0]["creative_angle"].startswith("Feature comparison"))

    def test_duplicate_rejection_feedback_avoids_a_near_identical_title(self):
        rejected_title = "Before You Choose Dog Beds: 3 Things to Think About"
        drafts = build_daily_topic_pin_drafts(
            "dog beds", max_drafts=5, production_date="2026-12-19",
            feedback=[{
                "reason_category": "Duplicate or too similar to another Pin",
                "opportunity_title_snapshot": rejected_title,
            }],
        )
        self.assertTrue(all(row["title"] != rejected_title for row in drafts))


    def test_existing_near_duplicate_titles_are_excluded_from_new_topic_batches(self):
        from difflib import SequenceMatcher
        existing_title = "What to Know Before You Buy Dog Beds Today"
        drafts = build_daily_topic_pin_drafts(
            "dog beds", max_drafts=10, production_date="2026-12-19",
            exclude_titles={existing_title},
        )
        self.assertTrue(drafts)
        self.assertTrue(all(
            SequenceMatcher(None, row["title"].casefold(), existing_title.casefold()).ratio() < 0.82
            for row in drafts
        ))

    def test_wrong_topic_feedback_stops_related_subtopic_expansion(self):
        drafts = build_daily_topic_pin_drafts(
            "dog beds",
            related_searches=["orthopedic dog beds", "cooling dog beds", "washable dog beds"],
            max_drafts=5, production_date="2026-12-19",
            feedback=[{"reason_category": "Wrong product or topic"}],
        )
        self.assertTrue(all("dog beds" in row["title"].lower() for row in drafts))
        self.assertTrue(all("orthopedic" not in row["title"].lower() for row in drafts))
        self.assertTrue(all("cooling" not in row["title"].lower() for row in drafts))

    def test_untrustworthy_claim_feedback_adds_a_verification_reminder(self):
        drafts = build_daily_topic_pin_drafts(
            "garden tools", max_drafts=2, production_date="2026-12-19",
            feedback=[{"reason_category": "Facts or claims are not trustworthy"}],
        )
        self.assertTrue(all("Verify exact specifications" in row["description"] for row in drafts))

    def test_copy_does_not_claim_unverified_ratings_or_prices(self):
        drafts = build_pin_drafts("best dog beds", max_drafts=5)
        combined = " ".join(row["title"] + " " + row["description"] for row in drafts).lower()
        for unsupported in ("4.8 stars", "five-star", "$19.99", "amazon's choice", "bestseller"):
            self.assertNotIn(unsupported, combined)

    def test_board_assignment_is_topic_matched(self):
        self.assertEqual(build_pin_drafts("best gifts for women")[0]["board_name"], "Gift Ideas for Women")
        self.assertEqual(build_pin_drafts("construction work gloves")[0]["board_name"], "Construction Gear That Works")
        self.assertEqual(build_pin_drafts("dog beds")[0]["board_name"], "Dog Beds & Pet Comfort")

if __name__ == "__main__":
    unittest.main()


class DailyPinQualityGateTests(unittest.TestCase):
    def test_rejects_platform_and_game_related_product_phrases(self):
        from content_pipeline import build_daily_topic_pin_drafts
        self.assertEqual(build_daily_topic_pin_drafts("best stickers whatsapp", max_drafts=5), [])
        self.assertEqual(build_daily_topic_pin_drafts("best stickers cs2", max_drafts=5), [])

    def test_removes_research_source_and_geography_suffixes(self):
        self.assertEqual(clean_topic("best water filters reddit"), "water filters")
        self.assertEqual(clean_topic("best compost bins uk"), "compost bins")

    def test_rejects_unusable_related_searches_but_keeps_core_product_topic(self):
        from content_pipeline import build_daily_topic_pin_drafts
        drafts = build_daily_topic_pin_drafts(
            "stickers", related_searches=["stickers whatsapp", "custom vinyl stickers"],
            max_drafts=10, production_date="2026-12-20",
        )
        self.assertTrue(drafts)
        self.assertTrue(all("whatsapp" not in row["title"].lower() for row in drafts))
        self.assertTrue(all("whatsapp" not in row["description"].lower() for row in drafts))

    def test_daily_drafts_pass_deterministic_review_quality_gate(self):
        from content_pipeline import build_daily_topic_pin_drafts, is_usable_daily_pin_draft
        drafts = build_daily_topic_pin_drafts("walking shoes", max_drafts=5, production_date="2026-12-20")
        self.assertTrue(drafts)
        self.assertTrue(all(is_usable_daily_pin_draft(row) for row in drafts))


class PinterestCategoryCopyQualityTests(unittest.TestCase):
    def test_new_pinterest_categories_get_category_specific_buying_checks(self):
        cases = {
            "wallets and card cases": "card capacity and slot layout",
            "glasses and sunglasses": "lens material and stated protection rating",
            "food storage containers": "food-contact material details",
            "home fragrance candles": "fragrance format and ingredients",
            "keychains": "attachment style and hardware",
            "hair tools": "heat settings and control range",
            "baseball hats": "head measurement and adjustability",
            "charms and pendants": "metal type and material details",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertIn(expected, category_checks(topic))

    def test_new_category_daily_drafts_include_market_specific_details(self):
        for topic, phrase in [
            ("wallets and card cases", "card slots"),
            ("sunglasses", "frame fit"),
            ("food storage containers", "lid fit"),
            ("home fragrance candles", "scent strength"),
            ("hair tools", "heat settings"),
        ]:
            with self.subTest(topic=topic):
                drafts = build_daily_topic_pin_drafts(topic, max_drafts=5, production_date="2026-12-20")
                self.assertTrue(drafts)
                self.assertTrue(any(phrase in (row["title"] + " " + row["description"]).lower() for row in drafts))
                self.assertTrue(all(20 <= len(row["title"]) <= 100 for row in drafts))
                self.assertTrue(all(70 <= len(row["description"]) <= 500 for row in drafts))


class FormerWeakMarketCopyTests(unittest.TestCase):
    def test_previous_weak_rotation_markets_get_specific_buying_checks(self):
        cases = {
            "socks for men": "fabric blend and material feel",
            "water filters": "exact filter and appliance compatibility",
            "solar lights outdoor": "stated brightness and lighting coverage",
            "stickers": "material and adhesive type",
            "books and learning": "subject and reader level",
            "bathroom organizers": "overall dimensions and available space",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertIn(expected, category_checks(topic))

    def test_former_weak_markets_generate_specific_daily_copy(self):
        for topic, phrase in [
            ("socks for men", "fabric"),
            ("water filters", "filter"),
            ("solar lights outdoor", "brightness"),
            ("stickers", "adhesive"),
            ("books and learning", "reader level"),
            ("bathroom organizers", "dimensions"),
        ]:
            with self.subTest(topic=topic):
                drafts = build_daily_topic_pin_drafts(topic, max_drafts=5, production_date="2026-12-20")
                self.assertTrue(drafts)
                self.assertTrue(any(phrase in (row["title"] + " " + row["description"]).lower() for row in drafts))


class MarketPhraseQualityRegressionTests(unittest.TestCase):
    def test_rejects_geographic_local_source_and_stale_promotion_queries(self):
        for topic in (
            "best washable dog beds australia",
            "best pet toys reviews",
            "best compost bins uk",
            "baking accessories shop near me",
            "best kids toys black friday deals",
        ):
            with self.subTest(topic=topic):
                self.assertEqual(build_daily_topic_pin_drafts(topic, max_drafts=5), [])

    def test_daily_batch_spreads_pins_across_distinct_related_searches_first(self):
        drafts = build_daily_topic_pin_drafts(
            "dog beds",
            related_searches=[
                "washable dog beds",
                "orthopedic dog beds",
                "dog beds near me",
                "dog beds australia",
            ],
            max_drafts=2,
            production_date="2026-12-22",
        )
        terms = [row["creative_angle"].rsplit(" — ", 1)[-1].casefold() for row in drafts]
        self.assertEqual(len(drafts), 2)
        self.assertEqual(len(set(terms)), 2)
        self.assertFalse(any("near me" in term or "australia" in term for term in terms))


class MarketPhraseQualityRegressionTests(unittest.TestCase):
    def test_rejects_geographic_local_source_and_stale_promotion_queries(self):
        for topic in (
            "best washable dog beds australia",
            "best pet toys reviews",
            "best compost bins uk",
            "baking accessories shop near me",
            "best kids toys black friday deals",
        ):
            with self.subTest(topic=topic):
                self.assertEqual(build_daily_topic_pin_drafts(topic, max_drafts=5), [])

    def test_daily_batch_spreads_pins_across_distinct_related_searches_first(self):
        drafts = build_daily_topic_pin_drafts(
            "dog beds",
            related_searches=[
                "washable dog beds",
                "orthopedic dog beds",
                "dog beds near me",
                "dog beds australia",
            ],
            max_drafts=2,
            production_date="2026-12-22",
        )
        terms = [row["creative_angle"].rsplit(" — ", 1)[-1].casefold() for row in drafts]
        self.assertEqual(len(drafts), 2)
        self.assertEqual(len(set(terms)), 2)
        self.assertFalse(any("near me" in term or "australia" in term for term in terms))
