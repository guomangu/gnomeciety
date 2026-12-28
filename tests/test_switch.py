import os
import unittest
from unittest.mock import Mock, patch
from dd import switch


def listing(active=1, revision=1, session="s"):
    return session, revision, [("a", "Bureau 1", active == 1, 2),
                               ("b", "Bureau 2", active == 2, 0)]


class SwitchTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DD_SIMULATE="0"))
        self.permissions = ["route:lan", "workspaces.list", "workspace.activate"]
        self.hosts = 1, [("pc", "PC", "unknown", self.permissions)]
        self.before = listing()
        self.inv = Mock(side_effect=[self.hosts, self.before])
        self.ask = Mock(return_value=True)

    def run_switch(self):
        return switch.execute(self.inv, "pc", 2, True, self.ask)

    def test_preview(self):
        result = switch.execute(self.inv, "pc", 2)
        self.assertEqual(result["state"], "PREVIEW")
        self.assertEqual(result["previous"], 1)
        self.assertEqual(self.inv.call_count, 2)

    def test_read_only(self):
        self.permissions.remove("workspace.activate")
        self.assertFalse(self.run_switch()["ready"])
        self.ask.assert_not_called()

    def test_cancel(self):
        self.ask.return_value = False
        self.assertEqual(self.run_switch()["state"], "CANCELLED")
        self.assertEqual(self.inv.call_count, 2)

    def test_active(self):
        self.assertEqual(switch.execute(self.inv, "pc", 1, True, self.ask)["state"], "ALREADY_ACTIVE")
        self.ask.assert_not_called()

    def test_conflict_after_confirmation(self):
        for changed in (listing(revision=2), listing(session="another"), listing(active=2)):
            self.inv.side_effect = [self.hosts, self.before, changed]
            self.assertEqual(self.run_switch()["state"], "STALE_WORKSPACE")
        self.assertFalse(any(c.args[0] == "ActivateWorkspace" for c in self.inv.call_args_list))

    def test_verify_by_identity(self):
        self.inv.side_effect = [self.hosts, self.before, self.before, ("op",),
                                ("PENDING", ""), ("DONE", ""), listing(2, 2)]
        with patch("dd.switch.time.sleep"):
            self.assertEqual(self.run_switch()["state"], "VERIFIED")
        self.assertEqual(self.inv.call_args_list[3].args[:-1],
                         ("ActivateWorkspace", "sssts", "pc", "s", "b", 1))

    def test_false_success(self):
        for after in (listing(2, 2, "different"), listing()):
            self.inv.side_effect = [self.hosts, self.before, self.before, ("op",), ("DONE", ""), after]
            self.assertEqual(self.run_switch()["state"], "NOT_CONFIRMED")

    def test_unknown_no_retry(self):
        self.inv.side_effect = [self.hosts, self.before, self.before, ("op",), ("PENDING", "")]
        with patch("dd.switch.time.monotonic", side_effect=[0, 21]):
            result = self.run_switch()
        self.assertEqual(result["state"], "UNKNOWN_OUTCOME")
        self.assertEqual(result["operation"], "op")
        self.assertEqual(self.inv.call_count, 4)

    def test_invalid_snapshot(self):
        for cards in ([], [("x", "X", False, 0)], [("x", "X", True, 1), ("x", "Y", False, 1)]):
            self.inv.side_effect = [self.hosts, ("s", 1, cards)]
            with self.assertRaisesRegex(ValueError, "INVALID_WORKSPACES"):
                self.run_switch()

    def test_dbus_round_trip(self):
        import test_bus
        session = test_bus.SessionTest()
        self.addCleanup(session.doCleanups)
        session.setUp()

        def rpc(name, signature, *args):
            return session.call(name, "(" + signature + ")", *args)

        for target in (2, 1):
            preview = switch.execute(rpc, "acer", target)
            self.assertEqual(preview["state"], "PREVIEW")
            result = switch.execute(rpc, "acer", target, True, self.ask)
            self.assertEqual(result["route"], "simulation")
            self.assertEqual(result["state"], "VERIFIED")
            self.assertEqual(result["active"], target)

    def test_confirmation_required(self):
        from io import StringIO
        with patch("sys.stdin", StringIO("")), patch("sys.stderr", StringIO()) as out:
            result = switch.execute(self.inv, "pc", 2, True)
        self.assertEqual(result["state"], "CANCELLED")
        self.assertIn("Remmina", out.getvalue())

    def test_invalid_position(self):
        with self.assertRaisesRegex(ValueError, "INVALID_POSITION"):
            switch.execute(self.inv, "pc", 3, True, self.ask)
        self.ask.assert_not_called()

    def test_simulation_must_not_use_live_daemon(self):
        with patch.dict(os.environ, DD_SIMULATE="1"), self.assertRaisesRegex(
                ValueError, "SIMULATION_REQUIRED"):
            self.run_switch()
        self.assertEqual(self.inv.call_count, 1)
