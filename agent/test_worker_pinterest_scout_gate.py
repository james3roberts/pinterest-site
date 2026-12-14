import unittest
from unittest.mock import patch

import worker


class InformationalDraftBudgetTests(unittest.TestCase):
    def test_nine_commercial_pins_do_not_earn_an_informational_pin(self):
        with patch.object(worker, "db", return_value=[
            {"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(9)
        ]), patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 0)

    def test_ten_commercial_pins_earn_one_informational_pin(self):
        with patch.object(worker, "db", return_value=[
            {"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(10)
        ]), patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 1)

    def test_new_commercial_batch_can_earn_one_info_pin_after_existing_five(self):
        with patch.object(worker, "db", return_value=[
            {"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(5)
        ]), patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}):
            self.assertEqual(worker.remaining_informational_pin_budget(additional_commercial=5), 1)

    def test_existing_info_pin_consumes_earned_allowance(self):
        rows = [
            {"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(10)
        ] + [{"id": "info-1", "pin_type": "informational"}]
        with patch.object(worker, "db", return_value=rows), patch.dict("os.environ", {"INFO_PIN_RATIO": "10"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 0)


class PinterestProductScoutGateTests(unittest.TestCase):
    def _run_upsert(self, source, record_type):
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return []
            if table == "agent_opportunities" and method == "POST":
                return [{"id": "opportunity-1"}]
            if table == "agent_research_items" and method == "GET":
                return []
            if table == "agent_research_items" and method == "POST":
                return [{"id": "research-1"}]
            return []

        item = {
            "title": "best orthopedic dog beds",
            "url": "https://trends.pinterest.com/",
            "summary": "Pinterest discovery signal",
            "source": source,
            "metadata": {"record_type": record_type},
        }
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "score_term", return_value=(60, "evergreen", {"qualified": True}, "Pets")), \
             patch.object(worker, "score_with_evidence", return_value=(60, {"qualified": True})), \
             patch.object(worker, "queue_automatic_product_scout") as queue:
            qualified = worker.upsert_opportunity(item, "run-1")
        return qualified, queue

    def test_qualified_pinterest_related_search_queues_product_scout(self):
        qualified, queue = self._run_upsert(
            "Pinterest Trends API",
            "pinterest_category_related_search",
        )
        self.assertTrue(qualified)
        queue.assert_called_once_with(
            "opportunity-1", "run-1", 60, "Pinterest Trends API"
        )

    def test_qualified_pinterest_keyword_trend_queues_product_scout(self):
        qualified, queue = self._run_upsert(
            "Pinterest Trends API",
            "pinterest_trending_keyword",
        )
        self.assertTrue(qualified)
        queue.assert_called_once()

    def test_category_aggregate_does_not_queue_product_scout(self):
        qualified, queue = self._run_upsert(
            "Pinterest Shopping Categories API",
            "pinterest_shopping_category",
        )
        self.assertTrue(qualified)
        queue.assert_not_called()


class InformationalBudgetConfigurationTests(unittest.TestCase):
    def test_invalid_ratio_uses_safe_default(self):
        with patch.object(worker, "db", return_value=[
            {"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(10)
        ]), patch.dict("os.environ", {"INFO_PIN_RATIO": "not-a-number"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 1)

    def test_ratio_is_clamped_to_supported_range(self):
        rows = [{"id": f"commercial-{index}", "pin_type": "commercial",
             "destination_url": f"https://retailer.example/item/{index}"} for index in range(10)]
        with patch.object(worker, "db", return_value=rows), patch.dict("os.environ", {"INFO_PIN_RATIO": "1"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 2)
        with patch.object(worker, "db", return_value=rows), patch.dict("os.environ", {"INFO_PIN_RATIO": "100"}):
            self.assertEqual(worker.remaining_informational_pin_budget(), 1)

 

class FeaturedTopicProductScoutGateTests(unittest.TestCase):
    def test_qualified_featured_related_search_queues_product_scout(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET": return []
            if table == "agent_opportunities" and method == "POST": return [{"id": "opportunity-1"}]
            if table == "agent_research_items" and method == "GET": return []
            if table == "agent_research_items" and method == "POST": return [{"id": "research-1"}]
            return []
        item = {
            "title": "best dog beds", "url": "https://trends.pinterest.com/",
            "summary": "Featured-topic related search", "source": "Pinterest Trends API",
            "metadata": {"record_type": "pinterest_featured_related_search"},
        }
        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "score_term", return_value=(60, "evergreen", {"qualified": True}, "Pets")), \
             patch.object(worker, "score_with_evidence", return_value=(60, {"qualified": True})), \
             patch.object(worker, "queue_automatic_product_scout") as queue:
            qualified = worker.upsert_opportunity(item, "run-1")
        self.assertTrue(qualified)
        queue.assert_called_once_with("opportunity-1", "run-1", 60, "Pinterest Trends API")


if __name__ == "__main__":
    unittest.main()
