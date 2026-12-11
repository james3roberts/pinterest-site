import unittest
from unittest.mock import patch
import worker


class WorkerProductDiscoveryTests(unittest.TestCase):
    def test_product_scout_persists_provider_products_separately_from_amazon_candidate(self):
        calls = []
        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_opportunities" and method == "GET":
                return [{"id":"opp-1","niche":"Gifts","opportunity_title":"best gifts for men under $50","score":60}]
            if table == "agent_research_items" and method == "GET":
                return [{"id":"research-1","source_name":"Google Trends RSS","source_url":"https://trends.google.com",
                         "headline":"best gifts for men under $50","summary":"signal","observed_at":"2026-12-10T00:00:00Z","metadata":{}}]
            if table == "agent_product_candidates" and method == "GET":
                return []
            if table == "agent_product_candidates" and method == "POST":
                self.assertEqual(payload["marketplace"], "amazon.com")
                self.assertIn("amazon.com/s?", payload["amazon_search_url"])
                return [{"id":"candidate-1"}]
            if table == "agent_product_discoveries" and method == "POST":
                self.assertEqual(payload[0]["provider"], "ebay_browse")
                self.assertEqual(payload[0]["product_title"], "Actual stainless steel tumbler")
                self.assertEqual(payload[0]["item_url"], "https://www.ebay.com/itm/123")
                self.assertEqual(payload[0]["price"], "18.99")
                self.assertEqual(payload[0]["opportunity_id"], "opp-1")
                return [{"id":"discovery-1"}]
            if table == "agent_tasks" and method == "PATCH":
                return [{"id":"task-1"}]
            return []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "search_products", return_value=[{
                 "provider":"ebay_browse","provider_item_id":"v1|123|0",
                 "product_title":"Actual stainless steel tumbler","item_url":"https://www.ebay.com/itm/123",
                 "price":"18.99","currency":"USD","marketplace":"EBAY_US","discovery_score":85,
             }]), \
             patch.object(worker, "create_pin_drafts_for_candidate", return_value={
                 "created":0,"present":0,"commercial_ready":0,"commercial_blocked":True,
                 "unrendered":0,"render_task_queued":False,
             }), patch.object(worker, "log"):
            worker.process_product_scout({"id":"task-1","input":{"opportunity_id":"opp-1"}})

        self.assertEqual(len([c for c in calls if c[0] == "agent_product_discoveries" and c[1] == "POST"]), 1)
        result = next(c[2]["result"] for c in calls if c[0] == "agent_tasks" and c[1] == "PATCH")
        self.assertEqual(result["product_discoveries_saved"], 1)
        self.assertFalse(result["product_discovery_is_listing_verification"])
        self.assertFalse(result["affiliate_destination_added"])


if __name__ == "__main__":
    unittest.main()
