import json
import unittest
from unittest.mock import patch
from gi.repository import Gio, GLib

from dd import __version__, bridge_doctor as diag, cli


class BridgeReport(unittest.TestCase):
    def setUp(self):
        self.call = self.enterContext(patch.object(diag.backend, "_session_bus")).return_value.call_sync
        self.call.return_value = GLib.Variant("(sub)", (__version__, 1, True))

    def test_runtime_status(self):
        for version, state, delegated, expected in [
                (__version__, 1, True, "ok"), (__version__, 2, False, "ok"),
                (__version__, 99, False, "ok"), (__version__, 1, False, "tiling_conflict"),
                ("0.1.0", 1, True, "version_mismatch")]:
            with self.subTest(state=state, version=version, delegated=delegated):
                self.call.return_value = GLib.Variant("(sub)", (version, state, delegated))
                report = diag.runtime()
                self.assertEqual(report["version"], version)
                self.assertEqual(report["o_tiling"], diag.STATES[state])
                self.assertIs(report["delegated"], delegated)
                self.assertEqual(report["status"], expected)
                self.assertEqual(self.call.call_args.args[3], "Runtime")
                self.assertEqual(self.call.call_args.args[6], Gio.DBusCallFlags.NO_AUTO_START)
                self.assertTrue(0 < self.call.call_args.args[7] <= 3000)

    def test_runtime_legacy_and_unavailable(self):
        for name, status in (("UnknownMethod", "legacy"), ("NoReply", "unknown")):
            self.call.side_effect = Gio.DBusError.new_for_dbus_error(
                "org.freedesktop.DBus.Error." + name, "secret")
            result = diag.runtime()
            self.assertEqual(result["status"], status)
            self.assertNotIn("secret", json.dumps(result))

    def test_local(self):
        with patch.object(diag, "extension_state", return_value="active"), patch.object(
                diag.backend, "_bridge", return_value={"workspaces": [{"name": "secret"}]}) as read:
            result = diag.report()
            self.assertEqual(result["workspace_count"], 1)
            self.assertEqual(result["runtime"]["status"], "ok")
            self.assertTrue(result["ready"])
            self.assertNotIn("secret", json.dumps(result))
            read.assert_called_once_with({"op": "workspaces.list"})

    def test_inactive(self):
        with patch.object(diag, "extension_state", return_value="inactive"), patch.object(
                diag.backend, "_bridge", side_effect=ValueError("BRIDGE_UNAVAILABLE")):
            self.assertIn("gnome-extensions enable", diag.report()["action"])

    def test_remote_error(self):
        args = cli.parser().parse_args(["workspaces", "list", "pc", "--diagnose"])
        for code in ("SESSION_LOCKED", "BRIDGE_UNAVAILABLE", "BACKEND_MISSING", "PRIVATE"):
            error = Gio.DBusError.new_for_dbus_error(cli.BUS + ".Error." + code, "secret")
            with patch.object(cli, "invoke", side_effect=error):
                result = cli.run(args)
                self.assertFalse(result["ready"])
                self.assertNotIn("secret", json.dumps(result))
                self.assertEqual(result["error"], code if code != "PRIVATE" else "UNKNOWN_OUTCOME")

    def test_normal_output_kept(self):
        cards = [("id", "work", True, 1)]
        with patch.object(cli, "invoke", return_value=("session", 5, cards)):
            args = cli.parser().parse_args(["workspaces", "list", "pc"])
            self.assertEqual(cli.run(args)["workspaces"], cards)
            args.diagnose = True
            self.assertEqual(cli.run(args), {"ready": True, "workspace_count": 1})

    def test_not_discovered(self):
        for status, action in [("present", "rouvrir"), ("absent", "rpm -V")]:
            with patch.object(diag, "extension_state", return_value="not_discovered"), \
                    patch.object(diag, "inventory", return_value={"system": status, "user": "absent"}), \
                    patch.object(diag.backend, "_bridge", side_effect=ValueError("BRIDGE_UNAVAILABLE")):
                self.assertIn(action, diag.report()["action"])

    def test_packaged_files(self):
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(diag.files(root), "absent")
            directory = Path(root) / "gnome-shell/extensions" / diag.UUID
            directory.mkdir(parents=True)
            self.assertEqual(diag.files(root), "invalid")
            (directory / "metadata.json").write_text(json.dumps({"uuid": diag.UUID, "shell-version": ["51"]}))
            self.assertEqual(diag.files(root), "incomplete")
