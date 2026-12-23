import os
import unittest
from unittest import mock

from worker import focus_topics


class FocusTopicTests(unittest.TestCase):
    def test_skips_terms_and_prefers_rising(self):
        topics = [{"topic": "motorcycle gloves", "pinterest_category_outbound_click_mom_pct": 9},
                  {"topic": "wallets", "pinterest_category_outbound_click_mom_pct": 5},
                  {"topic": "stickers"}]
        with mock.patch.dict(os.environ, {"JRC_SKIP_TERMS": "motorcycle"}):
            self.assertEqual([t["topic"] for t in focus_topics(topics)], ["wallets"])
            self.assertEqual([t["topic"] for t in focus_topics(topics[2:])], ["stickers"])
