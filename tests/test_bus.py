"""Test actual Gio marshalling over anonymous pipes, without the user's bus."""
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from gi.repository import Gio, GioUnix, GLib

from dd import waypipe_sessions
from dd.service import MANAGER, PATH, SEARCH, XML, Manager


def connection(read, write):
    stream = Gio.SimpleIOStream.new(GioUnix.InputStream.new(read, True),
                                    GioUnix.OutputStream.new(write, True))
    return Gio.DBusConnection.new_sync(stream, None, Gio.DBusConnectionFlags.NONE,
                                       None, None)


class SessionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, DD_SIMULATE="1", XDG_RUNTIME_DIR=tmp.name,
                         XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        a, b = os.pipe()
        c, d = os.pipe()
        self.server, self.client = connection(a, d), connection(c, b)
        self.manager = Manager(self.server)
        self.addCleanup(self.manager.pool.shutdown)
        self.addCleanup(self.manager.pointer_pool.shutdown)
        for iface in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
            registration = self.server.register_object(
                PATH, iface, self.manager.dispatch, None, None)
            self.addCleanup(self.server.unregister_object, registration)
        self.addCleanup(self.client.close_sync, None)
        self.addCleanup(self.drain_manager)

    def drain_manager(self):
        # Search can queue a background refresh just before a test returns.
        # Deliver its signal before closing the private bus, never in the next test.
        deadline = time.monotonic() + 4
        context = GLib.MainContext.default()
        while self.manager.pending and time.monotonic() < deadline:
            if not context.iteration(False):
                time.sleep(0.005)
        self.assertEqual(self.manager.pending, 0)

    def call(self, method, signature, *args, iface=MANAGER):
        done = []

        def finish(conn, result):
            done.append(result)

        self.client.call(None, PATH, iface, method, GLib.Variant(signature, args),
                         None, Gio.DBusCallFlags.NONE, 2500, None, finish)
        while not done:
            GLib.MainContext.default().iteration(True)
        return self.client.call_finish(done[0]).unpack()

    def status(self, operation):
        end = time.monotonic() + 4
        while time.monotonic() < end:
            result = self.call("Status", "(s)", operation)
            if result[0] != "PENDING":
                return result
        self.fail("operation timed out")

    def test_restore_only_shell_and_exact_forget(self):
        store = self.manager._restore = Mock()
        row = ("pc", "app.desktop", "PAUSED")
        store.rows.return_value = [row]
        store.due.return_value = []
        store.forget.return_value = True
        with self.assertRaisesRegex(GLib.Error, "DENIED"):
            self.call("RestoreWaypipe", "(b)", True)
        with self.assertRaisesRegex(GLib.Error, "DENIED"):
            self.call("ForgetWaypipe", "(ss)", *row[:2])
        store.due.assert_not_called()
        store.forget.assert_not_called()
        with patch("dd.service.shell_sender", return_value=True):
            self.assertEqual(self.call("RestoreWaypipe", "(b)", False), ([row],))
            store.due.assert_called_once_with(False, set())
            self.assertEqual(self.call("ForgetWaypipe", "(ss)", *row[:2]), (True,))
            store.forget.assert_called_once_with(*row[:2])

    def test_restore_profiles_and_no_destructive_actions(self):
        store = self.manager._restore = Mock()
        store.rows.return_value = []
        store.valid.return_value = True
        observed = []

        def simulate(host, request, isolated=False):
            with waypipe_sessions.reserve(host, request["app"]) as slot:
                slot.observer.validate()
                slot.observer.started(12345)
                observed.append((request, isolated))
            slot.observer.exited(False, True)
            return {"state": "START_REQUESTED"}

        with (patch("dd.service.shell_sender", return_value=True),
              patch("dd.backend.session_ready", return_value=True),
              patch("dd.backend.call", side_effect=simulate)):
            for target, mode in (("current", False), ("app-isolated", "app"),
                                 ("app-isolated-pointer", "app-pointer"), ("game-isolated", True)):
                app = "Borderlands 2.desktop" if mode is True else "editor.desktop"
                fields = ("pc", app, "auto", target)
                store.due.return_value = [fields]
                self.call("RestoreWaypipe", "(b)", True)
                self.drain_manager()
                self.assertEqual(len(observed), 1)
                req, actual = observed.pop()
                self.assertEqual(actual, mode)
                self.assertEqual((req["app"], req["profile"]), fields[1:3])
                self.assertNotIn("window_request", req)
                self.assertNotIn("restart_steam", req)
                self.assertEqual(req.get("game_mode"), "game-1080p" if mode is True else None)
                store.finish.assert_called_with(*fields[:2], pid=12345)
                store.disconnected.assert_called_with(*fields[:2])
            for target in ("restart-steam", "restart-steam-plain", "window-direct",
                           "window-isolated", "prefer-direct", "prefer-isolated"):
                store.due.return_value = [("pc", "steam.desktop", "auto", target)]
                self.call("RestoreWaypipe", "(b)", True)
                self.drain_manager()
                store.finish.assert_called_with("pc", "steam.desktop", "DENIED")
            self.assertFalse(observed)
            store.forget.assert_not_called()

    def test_restore_cancelled_during_ssh(self):
        fields = ("pc", "app.desktop", "auto", "current")
        store = self.manager._restore = Mock()
        store.rows.return_value = []
        store.valid.return_value = True
        store.due.side_effect = lambda enabled, active: [fields] if enabled and fields[:2] not in active else []
        entered, resume = threading.Event(), threading.Event()

        def simulate(host, request):
            with waypipe_sessions.reserve(host, request["app"]) as slot:
                entered.set()
                resume.wait(3)
                slot.observer.validate()
                slot.observer.started(12345)
            return {"state": "START_REQUESTED"}

        for forget in (False, True):
            entered.clear()
            resume.clear()
            with (patch("dd.service.shell_sender", return_value=True),
                  patch("dd.backend.session_ready", return_value=True),
                  patch("dd.backend.call", side_effect=simulate) as remote):
                try:
                    self.call("RestoreWaypipe", "(b)", True)
                    self.assertTrue(entered.wait(2))
                    self.call("RestoreWaypipe", "(b)", True)
                    if forget:
                        store.forget.return_value = True
                        self.call("ForgetWaypipe", "(ss)", *fields[:2])
                    else:
                        self.call("RestoreWaypipe", "(b)", False)
                finally:
                    resume.set()
                    self.drain_manager()
                remote.assert_called_once()
                store.finish.assert_called_with(*fields[:2], "PAUSED")
                self.assertFalse(self.manager.launches)

    def test_manual_launch_only_live_shell_child_and_exit_policy(self):
        store = self.manager._restore = Mock()
        store.remember.return_value = True
        traces = []

        def simulate(host, request, isolated=False):
            with waypipe_sessions.reserve(host, request["app"]) as slot:
                traces.append(slot.observer)
                if slot.observer:
                    slot.observer.started(12345)
            return {"state": "START_REQUESTED"}

        def launch(target):
            operation, = self.call("Launch", "(sssss)", "pc", "editor.desktop",
                                   "auto", target, str(len(self.manager.operations)))
            self.assertEqual(self.status(operation), ("DONE", "START_REQUESTED"))
            return traces.pop()

        with patch("dd.backend.call", side_effect=simulate):
            self.assertIsNone(launch("current"))
            with patch("dd.service.shell_sender", return_value=True):
                for target in ("window-direct", "window-isolated", "restart-steam", "restart-steam-plain"):
                    self.assertIsNone(launch(target))
                store.remember.assert_not_called()
                for stopped, interrupted, active, keep in (
                        (True, True, False, False), (False, False, True, False),
                        (False, False, False, True), (False, True, True, True)):
                    store.reset_mock()
                    observer = launch("prefer-isolated")
                    key = ("pc", "editor.desktop")
                    store.remember.assert_called_once_with(*key, "auto", "app-isolated", pid=12345)
                    with patch("dd.backend.session_ready", return_value=active):
                        observer.exited(stopped, interrupted)
                    if keep:
                        store.disconnected.assert_called_once_with(*key)
                        store.forget.assert_not_called()
                    else:
                        store.forget.assert_called_once_with(*key)
                        store.disconnected.assert_not_called()

    def test_share_choice_via_bus(self):
        for mode in ("prefer", "window"):
            for target in ("direct", "isolated"):
                choice = mode + "-" + target
                with patch("dd.backend.call", return_value={"state": "WINDOW_REQUESTED"}) as remote:
                    op, = self.call("Launch", "(sssss)", "acer", "steam.desktop", "auto", choice, choice)
                    self.assertEqual(self.status(op), ("DONE", "WINDOW_REQUESTED"))
                    self.assertEqual(remote.call_args.args[1]["window_request"],
                                     "only" if mode == "window" else "prefer")
                    self.assertEqual(remote.call_args.kwargs.get("isolated"), "app" if target == "isolated" else None)

    def test_remmina_profile_only_via_bus(self):
        with patch("dd.backend.call", return_value={"state": "PROFILE_OPENED"}) as remote:
            op, = self.call("OpenView", "(ssss)", "acer", "remmina-target", "", "view1")
            self.assertEqual(self.status(op), ("DONE", "PROFILE_OPENED"))
            self.assertEqual(remote.call_args.args[1]["mode"], "remmina-target")

    def test_local_window_check(self):
        with patch("dd.waypipe_sessions.owns_client", side_effect=lambda pid: pid == 42):
            self.assertEqual(self.call("IsWaypipeClient", "(u)", 42), (True,))
            self.assertEqual(self.call("IsWaypipeClient", "(u)", 99), (False,))

    def test_isolated_client_allows_display_adaptation_without_game_permissions(self):
        with (patch("dd.waypipe_sessions.owns_client", return_value=True) as generic,
              patch("dd.waypipe_sessions.owns_isolated_client", side_effect=lambda pid: pid == 42),
              patch("dd.waypipe_sessions.owns_isolated_game", return_value=False) as game):
            self.assertEqual(self.call("IsIsolatedClient", "(u)", 42), (True,))
            self.assertEqual(self.call("IsIsolatedClient", "(u)", 99), (False,))
            game.assert_not_called()
            generic.assert_not_called()
            self.assertEqual(self.call("IsIsolatedGameClient", "(u)", 42), (False,))

    def test_isolated_game_client_is_not_a_generic_waypipe_client(self):
        with (patch("dd.waypipe_sessions.owns_client", return_value=True) as generic,
              patch("dd.waypipe_sessions.owns_isolated_game", side_effect=lambda pid: pid == 42) as game):
            self.assertEqual(self.call("IsIsolatedGameClient", "(u)", 42), (True,))
            self.assertEqual(self.call("IsIsolatedGameClient", "(u)", 99), (False,))
            game.assert_called_with(99)
            generic.assert_not_called()
            self.assertEqual(self.call("IsWaypipeClient", "(u)", 99), (True,))

    def test_pointer_sender_must_own_shell_name(self):
        from dd.service import shell_sender
        bus = Mock()
        bus.call_sync.return_value = GLib.Variant("(s)", (":1.12",))
        self.assertFalse(shell_sender(bus, "org.gnome.Shell"))
        bus.call_sync.assert_not_called()
        self.assertTrue(shell_sender(bus, ":1.12"))
        args = bus.call_sync.call_args.args
        self.assertEqual(args[3], "GetNameOwner")
        self.assertEqual(args[4].unpack(), ("org.gnome.Shell",))
        bus.call_sync.return_value = GLib.Variant("(s)", (":1.14",))
        self.assertFalse(shell_sender(bus, ":1.12"))

    def test_pointer_opt_in_requires_shell_and_is_local(self):
        args = ("acer", "steam.desktop", "auto", "app-isolated-pointer", "capture")
        with patch("dd.backend.call", return_value={"state": "START_REQUESTED"}) as remote:
            with self.assertRaisesRegex(GLib.Error, "DENIED"):
                self.call("Launch", "(sssss)", *args)
            remote.assert_not_called()
            with patch("dd.service.shell_sender", return_value=True):
                operation, = self.call("Launch", "(sssss)", *args)
                self.assertEqual(self.status(operation), ("DONE", "START_REQUESTED"))
                remote.assert_called_once_with("acer", dict(v=1, id="capture", op="app.prepare",
                    app="steam.desktop", profile="auto"), isolated="app-pointer")

    def test_native_capture_checks_sender_and_pointer_ownership(self):
        native = Mock()
        with (patch.dict("sys.modules", {"dd.native_pointer": native}),
              patch("dd.waypipe_sessions.owns_isolated_pointer", side_effect=lambda pid: pid == 42)):
            self.assertEqual(self.call("IsIsolatedPointerClient", "(u)", 42), (True,))
            self.assertEqual(self.call("IsIsolatedPointerClient", "(u)", 43), (False,))
            self.assertEqual(self.call("SetIsolatedPointer", "(ub)", 42, True), ("denied",))
            with patch("dd.service.shell_sender", return_value=True):
                self.assertEqual(self.call("SetIsolatedPointer", "(ub)", 43, True), ("denied",))
                native.request.assert_not_called()
                for capture, response in ((True, "pending"), (False, "free"), (True, "bad")):
                    native.request.return_value = response
                    result = self.call("SetIsolatedPointer", "(ub)", 42, capture)
                    self.assertEqual(result, ("error" if response == "bad" else response,))
                    native.request.assert_called_once_with(42, capture)
                    native.request.reset_mock()
                native.request.side_effect = TimeoutError()
                self.assertEqual(self.call("SetIsolatedPointer", "(ub)", 42, True), ("error",))

    def test_game_modes_require_launch_permission(self):
        hosts = {"play": {"name": "Play", "permissions": ["app.prepare"]},
                 "browse": {"name": "Browse", "permissions": ["catalog.list"]}}
        with patch.object(self.manager, "current_hosts", return_value=hosts):
            _, rows = self.call("GetSnapshot", "(t)", 0)
        rights = {row[0]: row[3] for row in rows}
        self.assertIn("game.modes", rights["play"])
        self.assertNotIn("game.modes", rights["browse"])
        for prefix in ("game.app:", "game.class:", "game.title:"):
            self.assertTrue(any(right.startswith(prefix) for right in rights["play"]))
            self.assertFalse(any(right.startswith(prefix) for right in rights["browse"]))
        self.assertEqual(hosts["play"]["permissions"], ["app.prepare"])

    def test_isolation_capability_requires_tools_and_launch_permission(self):
        hosts = {"play": {"name": "Play", "permissions": ["app.prepare"]},
                 "browse": {"name": "Browse", "permissions": ["catalog.list"]}}
        with patch.object(self.manager, "current_hosts", return_value=hosts):
            for available in (True, False):
                with self.subTest(available=available), patch("dd.game_isolation.available", return_value=available):
                    _, rows = self.call("GetSnapshot", "(t)", 0)
                    rights = {row[0]: row[3] for row in rows}
                    self.assertEqual("game.isolated" in rights["play"], available)
                    self.assertEqual("app.isolated" in rights["play"], available)
                    self.assertEqual("app.safe" in rights["play"], available)
                    self.assertEqual("app.pointer" in rights["play"], available)
                    self.assertNotIn("app.pointer", rights["browse"])
                    self.assertNotIn("app.safe", rights["browse"])
                    self.assertNotIn("app.isolated", rights["browse"])
                    self.assertIn("game.modes", rights["play"])
                    self.assertNotIn("game.isolated", rights["browse"])
        self.assertEqual(hosts["play"]["permissions"], ["app.prepare"])

    def test_native_isolation_without_xwayland(self):
        with patch("dd.game_isolation.available", side_effect=lambda require_xwls=True: not require_xwls):
            _, rows = self.call("GetSnapshot", "(t)", 0)
        rights = next(row[3] for row in rows if row[0] == "acer")
        self.assertIn("app.isolated", rights)
        self.assertNotIn("game.isolated", rights)

    def test_isolated_app_preserves_plain_remote_request(self):
        with (patch("dd.game_isolation.available", return_value=True),
              patch("dd.backend.call", return_value={"state": "START_REQUESTED"}) as remote):
            for index, app in enumerate(("org.gnome.Calculator.desktop", "other.desktop", "steam.desktop")):
                with self.subTest(app=app):
                    rid = f"app{index}"
                    args = ("acer", app, "auto", "app-isolated", rid)
                    operation, = self.call("Launch", "(sssss)", *args)
                    self.assertEqual(self.status(operation), ("DONE", "START_REQUESTED"))
                    self.assertEqual(self.call("Launch", "(sssss)", *args), (operation,))
                    remote.assert_called_once_with("acer", dict(v=1, id=rid, op="app.prepare",
                        app=app, profile="auto"), isolated="app")
                    remote.reset_mock()

    def test_isolated_game_maps_to_remote_1080p_only(self):
        with (patch("dd.game_isolation.available", return_value=True),
              patch("dd.backend.call", return_value={"state": "START_REQUESTED"}) as remote):
            args = ("acer", "Borderlands 2.desktop", "auto", "game-isolated", "isolated1")
            operation, = self.call("Launch", "(sssss)", *args)
            self.assertEqual(self.status(operation), ("DONE", "START_REQUESTED"))
            self.assertEqual(self.call("Launch", "(sssss)", *args), (operation,))
            remote.assert_called_once_with("acer", dict(v=1, id="isolated1", op="app.prepare",
                app="Borderlands 2.desktop", profile="auto", game_mode="game-1080p",
                without_mangohud=True), isolated=True)

    def test_game_modes_never_request_a_restart(self):
        with patch("dd.service.remote", return_value={"state": "START_REQUESTED"}) as remote:
            for mode in ("game-720p", "game-1080p"):
                with self.subTest(mode=mode):
                    args = ("acer", "Borderlands 2.desktop", "auto", mode, mode)
                    key, = self.call("Launch", "(sssss)", *args)
                    self.assertEqual(self.status(key), ("DONE", "START_REQUESTED"))
                    self.assertEqual(self.call("Launch", "(sssss)", *args), (key,))
                    remote.assert_called_once_with("acer", dict(v=1, id=mode, op="app.prepare",
                        app="Borderlands 2.desktop", profile="auto", game_mode=mode,
                        without_mangohud=True))
                    remote.reset_mock()
            with self.assertRaisesRegex(GLib.Error, "INVALID_REQUEST"):
                self.call("Launch", "(sssss)", "acer", "Borderlands 2.desktop",
                          "auto", "game-unknown", "invalid")
            remote.assert_not_called()

    def test_search_launch_failure(self):
        self.call("ListApps", "(sss)", "acer", "calc", "")
        ids, = self.call("GetInitialResultSet", "(as)", ["calc", "acer"], iface=SEARCH)
        with patch("dd.service.remote", side_effect=ValueError("WAYPIPE_INVITATION_REQUIRED")), \
                patch.object(self.manager, "signal") as signal:
            self.call("ActivateResult", "(sasu)", ids[0], ["acer"], 1, iface=SEARCH)
            op, = self.manager.operations
            self.assertEqual(self.status(op), ("FAILED", "WAYPIPE_INVITATION_REQUIRED"))
            signal.assert_any_call("SearchLaunchFailed", "WAYPIPE_INVITATION_REQUIRED")

    def test_session(self):
        _, hosts = self.call("GetSnapshot", "(t)", 0)
        self.assertEqual({h[0] for h in hosts}, {"acer", "dell"})
        rows, cursor = self.call("ListApps", "(sss)", "acer", "calc", "")
        self.assertEqual(len(rows), 1)
        self.assertEqual(cursor, "")
        ids, = self.call("GetInitialResultSet", "(as)", ["calc", "acer"], iface=SEARCH)
        meta, = self.call("GetResultMetas", "(as)", ids, iface=SEARCH)
        self.assertIn("Calculatrice", meta[0]["name"])
        self.assertIn("Waypipe", meta[0]["name"])
        self.assertEqual(self.call("GetInitialResultSet", "(as)", ["calculator", "acer"], iface=SEARCH), (ids,))
        session, revision, cards = self.call("ListWorkspaces", "(s)", "acer")
        desktop_ids, = self.call("GetInitialResultSet", "(as)", ["bureaux", "acer"], iface=SEARCH)
        self.assertEqual(len(desktop_ids), len(cards) + 1)
        with patch.object(self.manager, "signal") as signal:
            self.call("ActivateResult", "(sasu)", desktop_ids[2], ["acer"], 1, iface=SEARCH)
            signal.assert_any_call("RevealWorkspace", "acer", session, cards[1][0])
        self.assertFalse(self.manager.operations)
        args = ("acer", session, cards[1][0], revision, "first")
        op, = self.call("ActivateWorkspace", "(sssts)", *args)
        self.assertEqual(self.status(op)[0], "DONE")
        self.assertEqual((op,), self.call("ActivateWorkspace", "(sssts)", *args))
        op, = self.call("ActivateWorkspace", "(sssts)", *args[:-1], "second")
        self.assertEqual(self.status(op), ("FAILED", "STALE_WORKSPACE"))
        op, = self.call("Launch", "(sssss)", "acer", rows[0][0], "auto", "", "third")
        self.assertEqual(self.status(op), ("DONE", "SIMULATED"))
        self.assertEqual(self.call("RevokeHost", "(s)", "acer"), ("REMOTE_PENDING",))
        with self.assertRaises(GLib.Error):
            self.call("ListApps", "(sss)", "acer", "", "")


if __name__ == "__main__":
    unittest.main()
