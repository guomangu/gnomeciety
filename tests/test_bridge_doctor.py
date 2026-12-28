import json
import unittest
from unittest.mock import patch
from gi.repository import Gio

from dd import bridge_doctor as diag, cli


class BridgeReport(unittest.TestCase):
    def test_local(self):
        with patch.object(diag, "extension_state", return_value="active"), patch.object(
                diag.backend, "_bridge", return_value={"workspaces": [{"name": "secret"}]}) as read:
            result = diag.report()
            self.assertEqual(result["workspace_count"], 1)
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
