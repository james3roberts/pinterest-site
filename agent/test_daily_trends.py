import unittest

from daily_trends import top_categories


class TopCategoryTests(unittest.TestCase):
    def test_ranks_every_row_by_growth_before_cutting(self):
        rows = [{"product_category": "duffel_bags", "pct_change_mom": 53},
                {"product_category": "cutting_boards", "pct_change_mom": 61},
                {"product_category": "cutting_boards", "pct_change_mom": 1}]
        self.assertEqual(top_categories(rows), [{"name": "Cutting Boards", "rise": 61},
                                                {"name": "Duffel Bags", "rise": 53}])
        self.assertEqual(len(top_categories(rows, limit=1)), 1)
