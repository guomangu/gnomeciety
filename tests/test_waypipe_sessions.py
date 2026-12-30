"""Real local process groups, no Wayland session, remote peer or SSH required."""
from concurrent.futures import ThreadPoolExecutor
import os
import select
import signal
import subprocess
import sys
import threading
import unittest
from unittest.mock import Mock, patch

from dd import waypipe_sessions as sessions


class WaypipeSessions(unittest.TestCase):
    def test_restart_cannot_overlap_startup(self):
        with sessions.reserve("pc", "steam.desktop"):
            with self.assertRaisesRegex(ValueError, "APP_ALREADY_RUNNING"):
                with sessions.reserve("pc", "Borderlands 2.desktop", restart=True):
                    self.fail("parallel startup")

    def child(self, script):
        process = subprocess.Popen([sys.executable, "-I", "-c", script],
                                   stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                   start_new_session=True)

        def cleanup():
            process.kill()
            process.wait(timeout=3)
            process.stdout.close()

        self.addCleanup(cleanup)
        return process

    def test_concurrent_steam_reservation(self):
        def attempt(host):
            with sessions.reserve(host, "steam.desktop"):
                return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            with sessions.reserve("host-a", "steam.desktop"):
                with self.assertRaisesRegex(ValueError, "^APP_ALREADY_RUNNING$"):
                    pool.submit(attempt, "host-a").result(timeout=2)
                self.assertTrue(pool.submit(attempt, "host-b").result(timeout=2))
                self.assertEqual(sessions.list_sessions("host-a"), [])
            # An aborted launch must not reserve Steam indefinitely.
            self.assertTrue(attempt("host-a"))

    def test_local_wayland_identity(self):
        with sessions.reserve("host-a", "steam.desktop") as slot:
            child = self.child("import time;time.sleep(10)")
            slot.attach(child)
            self.assertTrue(sessions.owns_client(child.pid))
            self.assertFalse(sessions.owns_client(os.getpid()))
            self.assertFalse(sessions.owns_client(2**32-1))
            self.assertTrue(sessions.stop("host-a", slot.id))
            self.assertFalse(sessions.owns_client(child.pid))

    def test_isolated_game_only_accepts_the_live_nested_compositor(self):
        # No desktop process is started. Model a session leader and its direct
        # child as separate PIDs, then break each ownership check in isolation.
        binaries = {"/proc/202/exe": "/usr/bin/kwin_wayland",
                    "/proc/101/exe": "/usr/bin/dbus-run-session"}
        with (patch.object(sessions, "_slots", {}),
              sessions.reserve("host-a", "Borderlands 2.desktop") as slot,
              patch.object(os, "getsid", return_value=101) as sid,
              patch.object(os, "getpgid", return_value=101) as pgid,
              patch.object(os.path, "samefile", side_effect=lambda a, b: binaries.get(a) == b),
              patch.object(sessions, "_parent_pid", return_value=101) as parent):
            child = Mock(pid=101, returncode=None)
            self.assertFalse(sessions.owns_isolated_game(202))
            slot.attach(child, isolated=True)
            self.assertTrue(sessions.owns_isolated_game(202))
            self.assertTrue(sessions.owns_isolated_client(202))
            for pid in (101, 303, -1, 0, 1, True, "202", 2**32 - 1):
                self.assertFalse(sessions.owns_isolated_game(pid))
            for field, value in (("isolated", False), ("app", "steam.desktop"),
                                 ("stop_requested", True), ("deadline", 14)):
                with self.subTest(field=field), patch.object(slot, field, value):
                    self.assertFalse(sessions.owns_isolated_game(202))
            with patch.object(child, "returncode", 0):
                self.assertFalse(sessions.owns_isolated_game(202))
            for probe in (sid, pgid, parent):
                probe.return_value = 999
                self.assertFalse(sessions.owns_isolated_game(202))
                probe.return_value = 101
            for filename in binaries:
                with patch.dict(binaries, {filename: "/usr/bin/unrelated"}):
                    self.assertFalse(sessions.owns_isolated_game(202))
            parent.side_effect = FileNotFoundError()
            self.assertFalse(sessions.owns_isolated_game(202))

    def test_application_session_has_only_display_rights_even_for_game_shortcuts(self):
        for app in ("org.example.Editor.desktop", "Borderlands 2.desktop"):
            with (self.subTest(app=app), patch.object(sessions, "_slots", {}),
                  sessions.reserve("test", app) as slot,
                  patch.object(sessions, "_compositor_child", return_value=True),
                  patch.object(os.path, "samefile", return_value=True)):
                slot.attach(Mock(pid=101, returncode=None), isolated="app")
                self.assertTrue(sessions.owns_isolated_client(202))
                self.assertFalse(sessions.owns_isolated_game(202))
                for mode in (False, 1, "unknown"):
                    with patch.object(slot, "isolated", mode):
                        self.assertFalse(sessions.owns_isolated_client(202))
                        self.assertFalse(sessions.owns_isolated_game(202))
                with patch.object(slot, "stop_requested", True):
                    self.assertFalse(sessions.owns_isolated_client(202))

    def test_pointer_grant_requires_live_explicit_session(self):
        for app, mode, allowed in (("steam.desktop", "app-pointer", True),
                                   ("steam.desktop", "app", False),
                                   ("steam.desktop", True, False),
                                   ("Borderlands 2.desktop", True, True),
                                   ("Borderlands 2.desktop", "app", False),
                                   ("unknown.desktop", False, False)):
            with (self.subTest(app=app, mode=mode), patch.object(sessions, "_slots", {}),
                  sessions.reserve("test", app) as slot,
                  patch.object(sessions, "_compositor_child", return_value=True) as trusted,
                  patch.object(os.path, "samefile", return_value=True)):
                child = Mock(pid=101, returncode=None)
                slot.attach(child, isolated=mode)
                self.assertEqual(sessions.owns_isolated_pointer(202), allowed)
                if mode == "app-pointer":
                    self.assertTrue(sessions.owns_isolated_client(202))
                    self.assertFalse(sessions.owns_isolated_game(202))
                for field, value in (("stop_requested", True), ("deadline", 1)):
                    with patch.object(slot, field, value):
                        self.assertFalse(sessions.owns_isolated_pointer(202))
                with patch.object(child, "returncode", 0):
                    self.assertFalse(sessions.owns_isolated_pointer(202))
                trusted.return_value = False
                self.assertFalse(sessions.owns_isolated_pointer(202))

    def test_capability_protected_kwin_needs_current_helper_attestation(self):
        parents = {303: 202, 202: 101, 404: 101}
        binaries = {"/proc/101/exe": "/usr/bin/dbus-run-session",
                    "/proc/303/exe": sys.executable,
                    "/proc/202/exe": PermissionError(), "/proc/404/exe": PermissionError()}

        def samefile(path, expected):
            actual = binaries[path]
            if isinstance(actual, Exception):
                raise actual
            return actual == expected

        with (patch.object(sessions, "_slots", {}),
              sessions.reserve("test", "steam_app_49520.desktop") as slot,
              patch.object(os, "getsid", return_value=101) as sid,
              patch.object(os, "getpgid", return_value=101) as pgid,
              patch.object(os.path, "samefile", side_effect=samefile),
              patch.object(sessions, "_kwin_stamp", return_value=700) as stamp,
              patch.object(sessions, "_parent_pid", side_effect=parents.get)):
            slot.attach(Mock(pid=101, returncode=None), isolated=True)
            check = sessions.owns_isolated_game
            self.assertFalse(check(202))
            for key, bad in (("/proc/303/exe", "/usr/bin/unrelated"),
                             ("/proc/202/exe", "/usr/bin/unrelated"),
                             ("/proc/101/exe", PermissionError())):
                with patch.dict(binaries, {key: bad}):
                    slot.attest_helper(303)
                self.assertFalse(check(202))
            with patch.dict(parents, {202: 555}):
                slot.attest_helper(303)
            self.assertFalse(check(202))
            slot.attest_helper(303)
            self.assertTrue(check(202))
            self.assertFalse(check(404))
            with patch.object(slot, "isolated", "app"), patch.object(slot, "compositor", None):
                self.assertFalse(sessions.owns_isolated_client(202))
                slot.attest_helper(303)
                self.assertTrue(sessions.owns_isolated_client(202))
                self.assertFalse(sessions.owns_isolated_client(404))
                self.assertFalse(check(202))
                with patch.object(sessions, "_kwin_stamp", return_value=701):
                    self.assertFalse(sessions.owns_isolated_client(202))
            for probe in (sid, pgid, stamp):
                with patch.object(probe, "return_value", 999):
                    self.assertFalse(check(202))
            for invalid in (FileNotFoundError(), "/usr/bin/unrelated"):
                with patch.dict(binaries, {"/proc/202/exe": invalid}):
                    self.assertFalse(check(202))
            with patch.dict(parents, {202: 555}):
                self.assertFalse(check(202))
            with patch.object(slot, "stop_requested", True):
                self.assertFalse(check(202))

    def test_kwin_stamp_rejects_this_test_process(self):
        with self.assertRaises(ValueError):
            sessions._kwin_stamp(os.getpid())

    def test_parent_pid_matches_live_process(self):
        self.assertEqual(sessions._parent_pid(os.getpid()), os.getppid())

    def test_natural_exit_releases_session(self):
        with sessions.reserve("host-a", "steam.desktop") as slot:
            slot.attach(self.child("raise SystemExit(7)"))
            self.assertEqual(slot.wait(timeout=3), 7)
        self.assertEqual(sessions.list_sessions("host-a"), [])
        with sessions.reserve("host-a", "steam.desktop"):
            pass

    def running(self, app, ignore_term):
        script = "import signal, time\n"
        if ignore_term:
            script += "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        script += "print('ready', flush=True)\ntime.sleep(15)"
        with sessions.reserve("host-a", app) as slot:
            child = self.child(script)
            slot.attach(child)
            self.assertTrue(select.select([child.stdout], [], [], 3)[0])
            self.assertEqual(child.stdout.readline(), b"ready\n")
            with self.assertRaises(subprocess.TimeoutExpired):
                slot.wait(timeout=0.01)
            watcher = threading.Thread(target=slot.wait, daemon=True)
            watcher.start()
        entries = [(sid, name) for sid, name in sessions.list_sessions("host-a") if name == app]
        self.assertEqual(len(entries), 1)
        return entries[0][0], child, watcher

    def test_stop_scoped_to_host_and_session(self):
        sid, steam, watcher = self.running("steam.desktop", True)
        other, calculator, second = self.running("calc.desktop", False)
        self.assertFalse(sessions.stop("host-b", sid))
        self.assertFalse(sessions.stop("host-a", "unknown"))
        self.assertIsNone(steam.returncode)
        self.assertTrue(sessions.stop("host-a", sid))
        watcher.join(timeout=3)
        self.assertFalse(watcher.is_alive())
        self.assertEqual(steam.returncode, -signal.SIGKILL)
        self.assertFalse(sessions.stop("host-a", sid))
        self.assertEqual(sessions.list_sessions("host-a"), [(other, "calc.desktop")])
        self.assertIsNone(calculator.returncode)
        self.assertTrue(sessions.stop("host-a", other))
        second.join(timeout=3)
        self.assertFalse(second.is_alive())
        self.assertEqual(calculator.returncode, -signal.SIGTERM)
        self.assertEqual(sessions.list_sessions("host-a"), [])
