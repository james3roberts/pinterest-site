import unittest

from content_pipeline import is_usable_daily_pin_draft
from featured_guides import GUIDES
from make_focus_pins import PINS, draft_for


class FocusPinTests(unittest.TestCase):
    def test_every_guide_has_pins_that_pass_the_copy_gate(self):
        self.assertLessEqual(set(PINS), {g["slug"] for g in GUIDES})
        for market, _, _, copies in PINS.values():
            for title, description in copies:
                self.assertTrue(is_usable_daily_pin_draft(draft_for(market, title, description)), title)
