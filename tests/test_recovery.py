import unittest
from unittest.mock import patch
from dd.service import Manager


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.manager = Manager(None)
        self.addCleanup(self.manager.pool.shutdown)

    @patch("dd.service.core.hosts")
    def test_profile_edit_only_invalidates_affected_catalog(self, hosts):
        hosts.side_effect = [{"a": {"user": "alice"}, "b": {}},
                             {"a": {"user": "bob"}, "b": {}}]
        self.manager.current_hosts()
        self.manager.catalogs = {"a": ([], 1), "b": ([], 2)}
        self.manager.retries["a"] = (0, 0, None)
        with patch.object(self.manager, "signal") as signal:
            self.manager.current_hosts()
            signal.assert_called_once_with("HostsChanged", 2)
        self.assertEqual(self.manager.catalogs, {"b": ([], 2)})
        self.assertEqual(self.manager.generation, {"a": 1})
        self.assertNotIn("a", self.manager.retries)

    @patch("dd.service.GLib.timeout_add", return_value=18)
    @patch("dd.service.random.uniform", return_value=1)
    def test_backoff(self, jitter, timer):
        with patch.object(self.manager, "read") as read:
            for delay in [1, 2, 4, 8, 16, 30, 30]:
                self.manager.retry_catalog("acer")
                self.manager.retry_catalog("acer")
                ms, callback = timer.call_args.args
                self.assertEqual(ms, 1000 * delay)
                callback()
                read.assert_called_with("acer", "catalog.list")
            self.assertEqual(timer.call_count, 7)
            self.assertEqual(read.call_count, 7)

    @patch("dd.service.GLib.timeout_add", return_value=42)
    @patch("dd.service.GLib.source_remove")
    def test_suspend_and_cancel(self, remove, timer):
        self.manager.retry_catalog("acer")
        self.manager.clear_retry("acer")
        remove.assert_called_once_with(42)
        self.manager.retries["acer"] = (-301, 4, None)
        self.manager.retry_catalog("acer")
        self.assertEqual(timer.call_count, 1)
