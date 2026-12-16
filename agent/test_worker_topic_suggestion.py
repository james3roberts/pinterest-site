import unittest
from unittest.mock import patch

import worker


class UserTopicSuggestionTests(unittest.TestCase):
    def test_suggestion_uses_the_same_opportunity_scoring_pipeline(self):
        task = {
            "id": "task-suggestion-1",
            "input": {
                "suggestion": "dog beds for older dogs",
                "requested_from": "phone_quick_suggestion",
            },
        }
        calls = []

        def fake_db(table, method="GET", payload=None, query=""):
            calls.append((table, method, payload, query))
            if table == "agent_research_runs" and method == "POST":
                return [{"id": "run-suggestion-1"}]
            return [{"id": "updated"}] if method == "PATCH" else []

        with patch.object(worker, "db", side_effect=fake_db), \
             patch.object(worker, "upsert_opportunity", return_value=True) as score, \
             patch.object(worker, "log"):
            worker.process_user_topic_suggestion(task)

        score.assert_called_once()
        signal, run_id = score.call_args.args
        self.assertEqual(signal["title"], "dog beds for older dogs")
        self.assertEqual(signal["source"], "User suggestion")
        self.assertEqual(run_id, "run-suggestion-1")
        run_update = next(payload for table, method, payload, _ in calls
                          if table == "agent_research_runs" and method == "PATCH")
        task_update = next(payload for table, method, payload, _ in calls
                           if table == "agent_tasks" and method == "PATCH")
        self.assertEqual(run_update["status"], "completed")
        self.assertEqual(task_update["status"], "completed")
        self.assertTrue(task_update["result"]["qualified_as_product_opportunity"])

    def test_blank_suggestion_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "requires input.suggestion"):
            worker.process_user_topic_suggestion({"id": "task-empty", "input": {"suggestion": " "}})


if __name__ == "__main__":
    unittest.main()
