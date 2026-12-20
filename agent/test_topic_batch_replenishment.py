import unittest

import worker


class CompletedTopicBatchReplenishmentTests(unittest.TestCase):
    def test_replenishes_when_previous_batch_created_pins(self):
        self.assertTrue(worker.should_replenish_completed_topic_task({
            "status": "completed",
            "result": {"pin_drafts_created": 3},
        }))

    def test_does_not_replenish_when_previous_batch_created_no_pins(self):
        self.assertFalse(worker.should_replenish_completed_topic_task({
            "status": "completed",
            "result": {"pin_drafts_created": 0},
        }))

    def test_legacy_completed_task_without_result_can_be_topped_up_once(self):
        self.assertTrue(worker.should_replenish_completed_topic_task({
            "status": "completed",
        }))

    def test_malformed_created_count_fails_closed(self):
        self.assertFalse(worker.should_replenish_completed_topic_task({
            "status": "completed",
            "result": {"pin_drafts_created": "unknown"},
        }))


if __name__ == "__main__":
    unittest.main()
