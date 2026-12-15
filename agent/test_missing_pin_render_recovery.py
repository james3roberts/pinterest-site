import unittest

from worker import missing_pin_render_owners


class MissingPinRenderRecoveryTests(unittest.TestCase):
    def test_groups_candidate_and_opportunity_owners(self):
        pins = [
            {"product_candidate_id": "candidate-a"},
            {"product_candidate_id": "candidate-b"},
            {"product_candidate_id": "candidate-a"},
            {"opportunity_id": "opportunity-a"},
            {"opportunity_id": "opportunity-b"},
            {"opportunity_id": "opportunity-a"},
            {"product_candidate_id": None, "opportunity_id": None},
            {},
        ]
        self.assertEqual(
            missing_pin_render_owners(pins),
            [
                {"owner_field": "candidate_id", "owner_id": "candidate-a"},
                {"owner_field": "candidate_id", "owner_id": "candidate-b"},
                {"owner_field": "opportunity_id", "owner_id": "opportunity-a"},
                {"owner_field": "opportunity_id", "owner_id": "opportunity-b"},
            ],
        )

    def test_candidate_link_takes_precedence_if_both_are_present(self):
        self.assertEqual(
            missing_pin_render_owners([{
                "product_candidate_id": "candidate-a",
                "opportunity_id": "opportunity-a",
            }]),
            [{"owner_field": "candidate_id", "owner_id": "candidate-a"}],
        )

    def test_empty_input_returns_no_owners(self):
        self.assertEqual(missing_pin_render_owners([]), [])


if __name__ == "__main__":
    unittest.main()
