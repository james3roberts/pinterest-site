import unittest
from unittest.mock import patch

import board_inventory_report as report


class BoardInventoryReportTests(unittest.TestCase):
    def test_pin_board_keeps_explicit_assignment(self):
        pin = {"board_name": "Pet Toys & Enrichment", "title": "Best dog toys"}
        self.assertEqual(report.pin_board(pin), "Pet Toys & Enrichment")

    def test_pin_board_uses_topic_routing_only_when_assignment_is_missing(self):
        pin = {"board_name": "", "title": "paper plates"}
        self.assertEqual(report.pin_board(pin), "Food & Drink Accessories")

    def test_private_alias_does_not_count_as_public_board(self):
        status, name = report.board_match_status(
            "Gift Ideas for Women",
            [{"name": "Gifts for Her", "privacy": "SECRET"}],
        )
        self.assertEqual(status, "PRIVATE BOARD ONLY — PUBLIC BOARD NEEDED")
        self.assertEqual(name, "Gifts for Her")

    def test_report_warns_when_pagination_safety_limit_is_reached(self):
        output = []
        with (
            patch.object(report.worker, "load_env"),
            patch.object(report.worker, "get_pinterest_access_token", return_value="token"),
            patch.object(report, "list_boards", return_value=[]),
            patch.object(report.worker, "db_all", return_value=[{}] * 50000),
            patch("builtins.print", side_effect=lambda *args, **kwargs: output.append(" ".join(map(str, args)))),
        ):
            result = report.main()

        self.assertEqual(result, 0)
        self.assertTrue(any("50,000-Pin safety limit" in line for line in output))

    def test_report_reads_all_pages_through_worker_pagination(self):
        with (
            patch.object(report.worker, "load_env"),
            patch.object(report.worker, "get_pinterest_access_token", return_value="token"),
            patch.object(report, "list_boards", return_value=[]),
            patch.object(report.worker, "db_all", return_value=[]) as db_all,
            patch("builtins.print"),
        ):
            result = report.main()

        self.assertEqual(result, 0)
        db_all.assert_called_once_with(
            "pinterest_pins",
            "select=id,title,board_name,status&status=in.(draft,ready)&order=created_at.asc,id.asc",
            max_rows=50000,
        )


if __name__ == "__main__":
    unittest.main()
