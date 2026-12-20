import unittest

from board_strategy import (
    KNOWN_EXISTING_BOARDS,
    board_for_topic,
    board_match_names,
    board_plan_for_topic,
    normalize_board_name,
)


class BoardStrategyTests(unittest.TestCase):
    def test_user_confirmed_existing_boards_are_reused_when_relevant(self):
        self.assertEqual(board_for_topic("construction work gloves"), "Construction Gear That Works")
        self.assertEqual(board_for_topic("small space closet organizers"), "Small Space Home Organization")
        self.assertEqual(board_for_topic("closet organizers"), "Small Space Home Organization")
        self.assertEqual(board_for_topic("affordable home decor ideas"), "Affordable Home Upgrades & Decor")
        self.assertEqual(len(KNOWN_EXISTING_BOARDS), 3)

    def test_new_commercial_markets_get_a_new_board_recommendation(self):
        cases = {
            "best gifts for women 2026": "Gift Ideas for Women",
            "best gifts for men": "Gift Ideas for Men",
            "holiday gifts for kids": "Gift Ideas for Kids",
            "dog beds": "Dog Beds & Pet Comfort",
            "insulated lunch bags": "Insulated Lunch Bags & Coolers",
            "walking shoes for seniors": "Walking Shoes & Comfort Footwear",
            "winter gloves for cycling": "Winter Gloves & Cold-Weather Gear",
            "wireless headphones": "Everyday Tech & Accessories",
            "travel jewelry organizers": "Travel Organizers & Accessories",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)
                self.assertEqual(board_plan_for_topic(topic)["action"], "CREATE PUBLIC BOARD")


    def test_broad_consumer_categories_receive_distinct_market_boards(self):
        cases = {
            "baby stroller": "Baby & Kids Essentials",
            "office desk supplies": "Office & School Essentials",
            "car dashcam": "Automotive & Car Accessories",
            "books and flashcards": "Books & Learning Finds",
            "guitar accessories": "Music & Instruments",
            "crochet and craft supplies": "Crafts & Hobby Supplies",
            "soccer balls": "Soccer Gear & Accessories",
            "garden tools": "Garden & Outdoor Living",
            "laundry washer": "Home Cleaning & Laundry",
            "water bottle tumbler": "Food & Drink Accessories",
            "coffee maker": "Kitchen & Meal Prep Essentials",
            "paper plates": "Food & Drink Accessories",
            "paper napkins": "Food & Drink Accessories",
            "coffee filters": "Food & Drink Accessories",
            "printer paper": "Office & School Essentials",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)
                self.assertEqual(board_plan_for_topic(topic)["action"], "CREATE PUBLIC BOARD")



    def test_specific_paper_and_food_storage_terms_prevent_broad_keyword_misrouting(self):
        cases = {
            "construction paper": "Office & School Essentials",
            "printer paper for construction plans": "Office & School Essentials",
            "copy paper": "Office & School Essentials",
            "food storage containers": "Food & Drink Accessories",
            "charms and pendants": "Fashion & Everyday Accessories",
            "coffee and tea cups": "Food & Drink Accessories",
            "socks for men": "Walking Shoes & Comfort Footwear",
            "water filters": "Food & Drink Accessories",
            "solar lights outdoor": "Garden & Outdoor Living",
            "stickers": "Crafts & Hobby Supplies",
            "meal prep containers": "Food & Drink Accessories",
            "lunch containers": "Food & Drink Accessories",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)



    def test_vehicle_and_travel_products_are_not_captured_by_general_storage_rules(self):
        cases = {
            "car trunk organizer": "Automotive & Car Accessories",
            "car phone mount": "Automotive & Car Accessories",
            "vehicle storage accessories": "Automotive & Car Accessories",
            "car seat covers": "Automotive & Car Accessories",
            "car bike rack": "Automotive & Car Accessories",
            "bike storage rack": "Cycling Accessories",
            "packing cubes": "Travel Organizers & Accessories",
            "travel toiletry bag organizer": "Travel Organizers & Accessories",
            "suitcase organizers": "Travel Organizers & Accessories",
            "bike lights": "Cycling Accessories",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)


    def test_pet_and_outdoor_sports_submarkets_get_separate_boards(self):
        cases = {
            "dog toys": "Pet Toys & Enrichment",
            "dog leashes": "Dog Walking & Leashes",
            "cat litter boxes": "Cat Litter & Hygiene",
            "aquarium accessories": "Aquarium & Fish Tank Essentials",
            "bird supplies": "Bird Care & Accessories",
            "pet products": "Pet Essentials",
            "camping equipment": "Camping & Outdoor Essentials",
            "hiking gear": "Hiking & Trail Gear",
            "fishing tackle": "Fishing Gear & Tackle",
            "cycling accessories": "Cycling Accessories",
            "pickleball gear": "Pickleball Gear & Accessories",
            "golf accessories": "Golf Gear & Accessories",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)

    def test_everyday_replenishment_markets_are_grouped_into_relevant_boards(self):
        self.assertEqual(
            board_for_topic("toothpaste Beauty & Personal Care"),
            "Beauty & Personal Care Finds",
        )
        self.assertEqual(
            board_for_topic("paper towels Home & Decor"),
            "Home Cleaning & Laundry",
        )
        self.assertEqual(
            board_for_topic("trash bags Household & Cleaning"),
            "Home Cleaning & Laundry",
        )

    def test_existing_board_plan_includes_action_and_useful_description(self):
        plan = board_plan_for_topic("construction work gloves")
        self.assertEqual(plan["action"], "USE EXISTING BOARD")
        self.assertEqual(plan["existing_board_name"], "Construction Gear That Works")
        self.assertIn("work gloves", plan["description"].lower())

    def test_live_inventory_can_override_the_known_board_list(self):
        plan = board_plan_for_topic("construction work gloves", existing_boards=["Different Board"])
        self.assertEqual(plan["action"], "CREATE PUBLIC BOARD")
        self.assertEqual(plan["existing_board_name"], "")

    def test_audience_matching_uses_whole_words(self):
        self.assertEqual(board_for_topic("gift guide for thermal socks"), "Gift Ideas")
        self.assertEqual(board_for_topic("gift guide for women thermal socks"), "Gift Ideas for Women")

    def test_existing_board_aliases_are_exact_and_normalized(self):
        self.assertIn(normalize_board_name("Gifts for Her"), board_match_names("Gift Ideas for Women"))
        self.assertEqual(normalize_board_name("Gift Ideas for Women!"), normalize_board_name(" gift ideas FOR women "))


    def test_dynamic_board_names_fit_the_database_limit(self):
        name = board_for_topic(" ".join(["extraordinarilylongproductmarket"] * 5))
        self.assertLessEqual(len(name), 50)
        self.assertTrue(name.endswith("Finds"))

    def test_unknown_topics_share_one_stable_catch_all_board(self):
        plan = board_plan_for_topic("something unusual")
        self.assertEqual(plan["board_name"], "Everyday Finds")
        self.assertIn("stable catch-all", plan["rationale"].lower())


if __name__ == "__main__":
    unittest.main()


class PinterestMomentumBoardRoutingTests(unittest.TestCase):
    def test_new_pinterest_markets_are_grouped_into_stable_boards(self):
        cases = {
            "wallets and card cases": "Fashion & Everyday Accessories",
            "glasses and sunglasses": "Fashion & Everyday Accessories",
            "keychains": "Fashion & Everyday Accessories",
            "baseball hats": "Fashion & Everyday Accessories",
            "hair tools": "Beauty & Personal Care Finds",
            "home fragrance candles": "Affordable Home Upgrades & Decor",
            "bags and luggage": "Travel Organizers & Accessories",
            "food storage containers": "Food & Drink Accessories",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(board_for_topic(topic), expected)

    def test_unmapped_searches_do_not_create_topic_specific_board_names(self):
        names = {
            board_for_topic("unusual product market alpha"),
            board_for_topic("unusual product market beta"),
        }
        self.assertEqual(names, {"Everyday Finds"})
