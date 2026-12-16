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
        self.assertEqual(board_for_topic("small space closet organizers"), "Small Space Home Organization")\n        self.assertEqual(board_for_topic("closet organizers"), "Small Space Home Organization")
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

    def test_unknown_topics_propose_a_dedicated_board(self):
        plan = board_plan_for_topic("something unusual")
        self.assertEqual(plan["action"], "CREATE PUBLIC BOARD")
        self.assertEqual(plan["board_name"], "Something Unusual Buying Guides")
        self.assertIn("something unusual", plan["description"].lower())


if __name__ == "__main__":
    unittest.main()
