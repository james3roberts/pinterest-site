import unittest

from worker import missing_pin_render_candidate_ids


class MissingPinRenderRecoveryTests(unittest.TestCase):
    def test_returns_unique_nonempty_candidate_ids(self):
        pins = [
            {"product_candidate_id": "candidate-a"},
            {"product_candidate_id": "candidate-b"},
            {"product_candidate_id": "candidate-a"},
            {"product_candidate_id": None},
            {"product_candidate_id": ""},
            {},
        ]
        self.assertEqual(
            missing_pin_render_candidate_ids(pins),
            ["candidate-a", "candidate-b"],
        )

    def test_empty_input_returns_no_candidates(self):
        self.assertEqual(missing_pin_render_candidate_ids([]), [])


if __name__ == "__main__":
    unittest.main()
