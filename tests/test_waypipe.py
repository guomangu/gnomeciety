from io import BytesIO, StringIO
from subprocess import TimeoutExpired
import threading
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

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
        self.enterContext(patch("dd.game.video_available", return_value=True))
        self.enterContext(patch("dd.steam_launch.running", return_value=False))
        self.enterContext(patch("dd.steam_launch.shortcut_present", return_value=True))
        self.enterContext(patch("dd.steam_probe.probe", return_value={"game-executable": True,
                                                                    "game-session": True, "game-helper": False}))
        self.enterContext(patch("dd.steam_events.recent_events", return_value={"game-recent-add": True}))
        self.run = self.enterContext(patch("subprocess.run"))
        self.run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(waypipe_check.tools()).encode())

    def test_two_connections_no_launch(self):
        report = waypipe_check.inspect("pc")
        self.assertTrue(report["ready"] and report["interactive"] and report["control"])
        self.assertCountEqual(report["apps"], backend.APPS)
        self.assertTrue(report["catalog_launch"])
        self.assertIs(report["borderlands_running"], True)
        self.assertIs(report["game_running"], True)
        self.assertIs(report["game_shortcut"], True)
        self.assertIs(report["steam_running"], False)
        self.assertIs(report["game_session"], True)
        self.assertIs(report["game_helper"], False)
        self.assertIs(report["game_recent_add"], True)
        self.assertIsNone(report["game_launcher"])
        self.plan.assert_called_once_with(self.host, interactive=True)
        self.assertEqual(self.run.call_args.args[0], ["ssh", "test@host", "distributed-desktops", "waypipe-tools"])

    def test_legacy_and_generic_catalog(self):
        self.run.return_value.stdout = b'{"waypipe":true,"dbus-run-session":true}'
        self.assertFalse(waypipe_check.inspect("pc")["catalog_launch"])
        self.assertIsNone(waypipe_check.inspect("pc")["game_helper"])
        self.run.return_value.stdout = b'{"waypipe":true,"dbus-run-session":true,"catalog-launch":true}'
        self.assertTrue(waypipe_check.inspect("pc")["ready"])

    def test_search_catalog(self):
        import time
        from dd.service import Manager
        self.host.update(name="Test", permissions=["catalog.list", "app.prepare"])
        manager = Manager(None)
        self.addCleanup(manager.pool.shutdown)
        manager.states["pc"] = "online"
        manager.catalogs["pc"] = ([("example.desktop", "Example")], time.monotonic())
        reply = Mock()
        manager.search("GetInitialResultSet", (["example"],), reply)
        reply.assert_called_once_with(["pc:example.desktop"])

    def test_denied_control(self):
        self.inspect.return_value = {"ready": False}
        self.assertFalse(waypipe_check.inspect("pc")["ready"])
        self.run.assert_not_called()

    def test_unexpected_ssh_output(self):
        self.run.return_value.stdout = b"not public"
        self.assertEqual(waypipe_check.inspect("pc")["error"], "WAYPIPE_SSH_FAILED")

    def test_missing_launch_capability_stops_at_hello(self):
        process = Mock(returncode=0, communicate=AsyncMock())
        process.stdin.drain = AsyncMock()

        def hello():
            message = json.loads(process.stdin.write.call_args.args[0])
            self.assertEqual(message["op"], "hello")
            return backend._line(dict(v=1, id=message["id"], ok=True,
                                      capabilities=["catalog.list", "workspaces.list"]))

        process.stdout.readline = AsyncMock(side_effect=hello)
        request = dict(v=1, id="request", op="app.prepare",
                       app="org.gnome.Calculator.desktop", profile="auto")
        with (patch("asyncio.create_subprocess_exec", return_value=process) as spawn,
              patch.object(backend, "_start") as start):
            with self.assertRaisesRegex(ValueError, "^WAYPIPE_INVITATION_REQUIRED$"):
                backend.call("pc", request)
            spawn.assert_awaited_once()
            process.stdin.write.assert_called_once()
            process.communicate.assert_awaited_once()
            start.assert_not_called()
            self.run.assert_not_called()

    def test_prerequisite_failures_do_not_open_interactive_channel(self):
        failures = [
            (dict(control_ready=True, missing=["app.prepare"], error="MISSING_PERMISSIONS"),
             "WAYPIPE_INVITATION_REQUIRED"),
            (dict(control_ready=True, checks={"waypipe_key": "missing"}, error="PREREQUISITES"),
             "WAYPIPE_KEY_MISSING"),
            (dict(control_ready=False, checks={"control_key": "missing"}, error="PREREQUISITES"),
             "CONTROL_KEY_MISSING"),
            (dict(control_ready=False, error="SSH_AUTH_DENIED"), "SSH_AUTH_DENIED"),
        ]
        for fields, expected in failures:
            with self.subTest(expected=expected), patch.object(backend, "_start") as start:
                self.inspect.return_value = dict(ready=False, **fields)
                report = waypipe_check.inspect("pc")
                self.assertEqual(report["error"], expected)
                self.assertEqual(report["control"], fields["control_ready"])
                self.assertFalse(report["ready"] or report["interactive"] or report["apps"])
                self.plan.assert_not_called()
                self.run.assert_not_called()
                start.assert_not_called()

    def test_interactive_ssh_and_old_companion(self):
        for status, stderr, expected in [
            (255, b"private: Permission denied (publickey).", "SSH_AUTH_DENIED"),
            (2, b"private: error: argument cmd: invalid choice: 'waypipe-tools'",
             "PEER_UPGRADE_REQUIRED"),
        ]:
            with self.subTest(status=status), patch.object(backend, "_start") as start:
                self.run.reset_mock()
                self.run.return_value = SimpleNamespace(returncode=status, stdout=b"", stderr=stderr)
                report = waypipe_check.inspect("pc")
                self.assertTrue(report["control"])
                self.assertFalse(report["ready"] or report["interactive"] or report["apps"])
                self.assertEqual(report["error"], expected)
                self.assertNotIn("private", json.dumps(report))
                self.run.assert_called_once()
                self.assertEqual(self.run.call_args.args[0][-1], "waypipe-tools")
                start.assert_not_called()

    def test_missing_app_no_ticket(self):
        request = dict(v=1, id="missing", op="app.prepare", profile="auto", app="steam.desktop")
        with (patch("dd.core.peer_permissions", return_value=["app.prepare"]),
              patch("dd.core.once", side_effect=lambda peer, req, action: action()),
              patch("dd.core.catalog", return_value=[]),
              patch("dd.core.prepare") as prepare, patch.object(backend, "_start") as start):
            with self.assertRaisesRegex(ValueError, "^APP_NOT_FOUND$"):
                backend._dispatch(request)
            prepare.assert_not_called()
            start.assert_not_called()

    def test_early_exit_sanitized_no_retry(self):
        for stderr, expected in [(b"private: Permission denied", "SSH_AUTH_DENIED"),
                                 (b"private diagnostic", "WAYPIPE_START_FAILED")]:
            child = Mock(stderr=BytesIO(stderr))
            child.wait.return_value = 1
            with self.subTest(code=expected), patch("subprocess.Popen", return_value=child) as spawn:
                with self.assertRaisesRegex(ValueError, "^" + expected + "$"):
                    backend._start(["waypipe", "ssh", "test@host"])
                spawn.assert_called_once()

    def test_late_exit_filtered_no_retry(self):
        # Simulate the three-second startup timeout, then release stderr on exit.
        thread = threading.Thread
        for status, expected in [(1, "Waypipe late failure: DISPLAY_BUSY\n"), (0, "")]:
            release = threading.Event()
            workers = []

            class DelayedStream(BytesIO):
                def read(self, length):
                    release.wait(timeout=2)
                    return super().read(length)

            def wait(timeout=None):
                if timeout is not None:
                    raise TimeoutExpired("waypipe", timeout)
                release.set()
                return status

            def start_thread(**kwargs):
                workers.append(thread(**kwargs))
                return workers[-1]

            child = Mock(stderr=DelayedStream(b"x" * 8189 + b"DISPLAY_BUSY private diagnostic"))
            child.wait.side_effect = wait
            with (self.subTest(status=status), patch("subprocess.Popen", return_value=child) as spawn,
                  patch("threading.Thread", side_effect=start_thread), patch("sys.stderr", new_callable=StringIO) as log):
                backend._start_waypipe(["waypipe", "ssh", "test@host"])
                for worker in workers:
                    worker.join(timeout=3)
                    self.assertFalse(worker.is_alive())
                spawn.assert_called_once()
                self.assertTrue(release.is_set())
                self.assertEqual(log.getvalue(), expected)

    def test_catalog_x11_negotiation(self):
        request = dict(v=1, id="demo", op="app.prepare", app="other.desktop", profile="auto")
        with patch("dd.backend._exchange", AsyncMock(return_value={"ticket": "a"*64, "use_xwls": True})), \
                patch("dd.backend._start") as start, patch("dd.backend.shutil.which") as which:
            for binary in (None, "/usr/bin/xwayland-satellite"):
                which.return_value = binary
                backend.call("pc", request)
                self.assertEqual("--xwls" in start.call_args.args[0], bool(binary))

    def test_client_forwards_opaque_desktop_ids(self):
        with patch("dd.backend._exchange", AsyncMock(return_value={"ticket": "a"*64})), \
                patch("dd.backend._start") as start:
            for app in ("org.gnome.Calculator.desktop", "steam.desktop", "other.desktop"):
                request = dict(v=1, id="demo", op="app.prepare", app=app, profile="auto")
                result = backend.call("pc", request)
                self.assertEqual(result, {"ok": True, "state": "START_REQUESTED"})
                args = start.call_args.args[0]
                self.assertEqual(args[0], "waypipe")
                self.assertEqual("--xwls" in args, app == "steam.desktop")
                self.assertEqual(args[-5:], ["ssh", "test@host", "distributed-desktops", "redeem", "a"*64])
                self.assertNotIn(app, args)
            self.assertEqual(start.call_count, 3)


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
            with patch.object(core, "catalog", return_value=[dict(id=app)]):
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

    def test_generic_entry_revalidated_at_redemption(self):
        import tempfile
        from dd import core
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as root, patch.dict(
                os.environ, HOME=root, XDG_CONFIG_HOME=root, XDG_RUNTIME_DIR=root,
                DD_PEER_ID="pc", DD_SIMULATE="0", WAYLAND_DISPLAY="waypipe-test"):
            core.save_config({"schema": 1, "hosts": {}, "peer_permissions": {"pc": ["app.prepare"]}})
            app = "example.desktop"
            request = dict(op="app.prepare", id="generic", v=1, app=app, profile="auto")
            with (patch.object(core, "catalog", return_value=[dict(id=app)]) as catalog,
                  patch("dd.catalog_launch.resolve", side_effect=[
                      (["/bin/echo", "old"], None), (["/bin/echo", "new value"], root)]) as resolve,
                  patch("subprocess.call", return_value=0) as call):
                ticket = backend._dispatch(request)["ticket"]
                call.assert_not_called()
                self.assertEqual(backend.redeem(ticket), 0)
                self.assertEqual(catalog.call_count, 2)
                self.assertEqual(resolve.call_count, 2)
                call.assert_called_once()
                self.assertEqual(call.call_args.args[0], ["dbus-run-session", "--", "/bin/echo", "new value"])
                self.assertEqual(call.call_args.kwargs["cwd"], root)

    def test_removed_entry_cannot_redeem(self):
        request = dict(op="app.prepare", id="removed", v=1, app="example.desktop", profile="auto")
        with (patch("dd.core.consume", return_value=request),
              patch("dd.core.catalog", return_value=[]),
              patch("subprocess.call") as call):
            with self.assertRaisesRegex(ValueError, "^APP_NOT_FOUND$"):
                backend.redeem("a" * 64)
            call.assert_not_called()
