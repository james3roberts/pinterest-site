import unittest
from unittest.mock import patch

import worker


class WorkerStartupTests(unittest.TestCase):
    def test_startup_recovery_retries_transient_connection_failure(self):
        with patch.object(worker, "recover_stale_tasks", side_effect=[OSError("network not ready"), None]) as recovery, \
             patch.object(worker.time, "sleep") as sleep:
            self.assertTrue(worker.startup_recovery_with_retry(max_attempts=3))
        self.assertEqual(recovery.call_count, 2)
        sleep.assert_called_once_with(5)

    def test_startup_recovery_stops_after_configured_attempts(self):
        with patch.object(worker, "recover_stale_tasks", side_effect=OSError("offline")) as recovery, \
             patch.object(worker.time, "sleep"):
            with self.assertRaisesRegex(OSError, "offline"):
                worker.startup_recovery_with_retry(max_attempts=2)
        self.assertEqual(recovery.call_count, 2)

