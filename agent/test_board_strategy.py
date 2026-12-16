import unittest

from board_strategy import board_for_topic, board_match_names, normalize_board_name


class BoardStrategyTests(unittest.TestCase):
    def test_audience_specific_gift_topics(self):
        self.assertEqual(board_for_topic("best gifts for women 2026"), "Gift Ideas for Women")
        self.assertEqual(board_for_topic("best gifts for men"), "Gift Ideas for Men")
        self.assertEqual(board_for_topic("holiday gifts for kids"), "Gift Ideas for Kids")
        self.assertEqual(board_for_topic("gift ideas"), "Gift Ideas")

    def test_product_topics_map_to_relevant_boards(self):
        self.assertEqual(board_for_topic("construction work gloves"), "Work Gear & Tools")
        self.assertEqual(board_for_topic("dog beds"), "Pet Essentials")
        self.assertEqual(board_for_topic("insulated lunch bags"), "Kitchen Finds")
        self.assertEqual(board_for_topic("wireless headphones"), "Tech & Everyday Gadgets")

    def test_audience_matching_uses_whole_words(self):
        # "thermal" contains the letters "her"; it must not turn a product topic
        # into a women's gift board unless the audience is actually named.
        self.assertEqual(board_for_topic("gift guide for thermal socks"), "Gift Ideas")
        self.assertEqual(board_for_topic("gift guide for women thermal socks"), "Gift Ideas for Women")

    def test_existing_board_aliases_are_exact_and_normalized(self):
        self.assertIn(normalize_board_name("Gifts for Her"), board_match_names("Gift Ideas for Women"))
        self.assertEqual(normalize_board_name("Gift Ideas for Women!"), normalize_board_name(" gift ideas FOR women "))

    def test_unknown_topics_use_general_buying_guides(self):
        self.assertEqual(board_for_topic("something unusual"), "Everyday Buying Guides")


if __name__ == "__main__":
    unittest.main()
