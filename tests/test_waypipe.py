import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from dd import backend, waypipe_check


class Waypipe(unittest.TestCase):
    def setUp(self):
        self.host = {"permissions": ["app.prepare"]}
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY="wayland-demo"))
        self.enterContext(patch("dd.core.hosts", return_value={"pc": self.host}))
        self.enterContext(patch("shutil.which", return_value="/test"))
        self.inspect = self.enterContext(patch("dd.readiness.inspect", return_value=dict(
            ready=True, effective=["app.prepare"])))
        self.plan = self.enterContext(patch("dd.backend._ssh", return_value=["test@host"]))
        self.run = self.enterContext(patch("subprocess.run"))
        self.run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(waypipe_check.tools()).encode())

    def test_two_connections_no_launch(self):
        report = waypipe_check.inspect("pc")
        self.assertTrue(report["ready"] and report["interactive"] and report["control"])
        self.assertCountEqual(report["apps"], backend.APPS)
        self.plan.assert_called_once_with(self.host, interactive=True)
        self.assertEqual(self.run.call_args.args[0], ["ssh", "test@host", "distributed-desktops", "waypipe-tools"])

    def test_denied_control(self):
        self.inspect.return_value = {"ready": False}
        self.assertFalse(waypipe_check.inspect("pc")["ready"])
        self.run.assert_not_called()

    def test_unexpected_ssh_output(self):
        self.run.return_value.stdout = b"not public"
        self.assertEqual(waypipe_check.inspect("pc")["error"], "WAYPIPE_SSH_FAILED")

    def test_calculator_and_steam(self):
        with patch("dd.backend._exchange", AsyncMock(return_value={"ticket": "a"*64})), \
                patch("dd.backend._start") as start:
            for app in backend.APPS:
                request = dict(v=1, id="demo", op="app.prepare", app=app, profile="auto")
                result = backend.call("pc", request)
                self.assertEqual(result, {"ok": True, "state": "START_REQUESTED"})
                args = start.call_args.args[0]
                self.assertEqual(args[0], "waypipe")
                self.assertEqual("--xwls" in args, app == "steam.desktop")
                self.assertEqual(args[-5:], ["ssh", "test@host", "distributed-desktops", "redeem", "a"*64])
            with self.assertRaisesRegex(ValueError, "UNSUPPORTED_APP"):
                backend.call("pc", dict(request, app="other.desktop"))
            self.assertEqual(start.call_count, 2)


class TicketLaunch(unittest.TestCase):
    def test_redeem_once_with_wayland_only(self):
        import tempfile
        from dd import core
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, HOME=root,
                XDG_CONFIG_HOME=root, XDG_RUNTIME_DIR=root, DD_PEER_ID="pc", DD_SIMULATE="0",
                DISPLAY=":0", WAYLAND_DISPLAY="waypipe-test"):
            core.save_config({"schema": 1, "hosts": {}, "peer_permissions": {"pc": ["app.prepare"]}})
            app = "org.gnome.Calculator.desktop"
            request = dict(op="app.prepare", id="one", v=1, app=app, profile="auto")
            ticket = backend._dispatch(request)["ticket"]
            with patch.object(core, "catalog", return_value=[dict(id=app)]), \
                    patch("subprocess.call", return_value=0) as call:
                self.assertEqual(backend.redeem(ticket), 0)
                with self.assertRaisesRegex(ValueError, "DENIED"):
                    backend.redeem(ticket)
                call.assert_called_once()
                self.assertEqual(call.call_args.args[0], ["dbus-run-session", "--", "gnome-calculator"])
                env = call.call_args.kwargs["env"]
                self.assertNotIn("DISPLAY", env)
                self.assertEqual(env["WAYLAND_DISPLAY"], "waypipe-test")
                self.assertEqual(env["GDK_BACKEND"], "wayland")
