"""Steam catalog entry and one-use ticket, without a real game or a display."""
import os
import tempfile
import unittest
from unittest.mock import patch

from dd import backend, core, steam_launch


class SteamShortcut(unittest.TestCase):
    argv = ["/usr/bin/steam", "steam://rungameid/49520"]

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=root, XDG_CONFIG_HOME=root,
                                    XDG_RUNTIME_DIR=root, DD_PEER_ID="pc", DD_SIMULATE="0",
                                    DISPLAY=":12", WAYLAND_DISPLAY="waypipe-demo",
                                    DBUS_SESSION_BUS_ADDRESS="unix:path=/test-bus"))
        core.save_config({"schema": 1, "hosts": {}, "peer_permissions": {"pc": ["app.prepare"]}})
        self.q = dict(v=1, op="app.prepare", app="Borderlands 2.desktop", profile="auto",
                      id="game1", allow_xwls=True)
        self.enterContext(patch.object(core, "catalog", return_value=[
            {"id": self.q["app"], "name": "Borderlands 2"}]))
        self.resolve = self.enterContext(patch("dd.catalog_launch.resolve", return_value=(self.argv, None)))
        self.busy = self.enterContext(patch("dd.steam_launch.running", return_value=False))
        self.enterContext(patch("shutil.which", return_value="/usr/bin/test"))
        self.run = self.enterContext(patch("subprocess.call", return_value=0))

    def test_catalog_ticket_uses_steam_environment(self):
        self.assertTrue(steam_launch.shortcut_present())
        response = backend._dispatch(self.q)
        self.assertTrue(response["use_xwls"])
        backend.redeem(response["ticket"])
        self.assertEqual(self.run.call_args.args[0], ["steam", "-applaunch", "49520"])
        env = self.run.call_args.kwargs["env"]
        self.assertEqual(env["DISPLAY"], ":12")
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/test-bus")
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend.redeem(response["ticket"])

    def test_steam_busy_or_satellite_missing(self):
        with self.assertRaisesRegex(ValueError, "GAME_XWAYLAND_MISSING"):
            backend._dispatch(dict(self.q, id="other", allow_xwls=False))
        self.busy.return_value = True
        with self.assertRaisesRegex(ValueError, "APP_ALREADY_RUNNING"):
            backend._dispatch(self.q)
        self.run.assert_not_called()

    def test_recheck_at_redemption(self):
        ticket = backend._dispatch(self.q)["ticket"]
        self.resolve.return_value = (["steam", "steam://rungameid/1"], None)
        with self.assertRaisesRegex(ValueError, "PROFILE_CHANGED"):
            backend.redeem(ticket)
        self.run.assert_not_called()

    def test_exact_local_command(self):
        self.assertTrue(steam_launch.borderlands(["xdg-open", "steam://run/49520"]))
        for cmd in (["other", self.argv[1]], self.argv + ["extra"], ["steam", "steam://run/495200"]):
            self.assertFalse(steam_launch.borderlands(cmd))
