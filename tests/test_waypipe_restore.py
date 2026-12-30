"""Exercise the private on-disk schema and scheduling without contacting peers."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from dd import waypipe_restore as restore


class RestoreTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir="."))).resolve()
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.root), DD_SIMULATE="0"))
        self.hosts = {
            f"pc{i}": dict(permissions=["app.prepare"], user="private-user",
                           control_key="/private/control", waypipe_key="/private/waypipe",
                           address=f"10.0.0.{i}", interface="lan")
            for i in range(1, 6)}
        self.enterContext(patch.object(restore.core, "hosts", return_value=self.hosts))
        self.keys = self.enterContext(patch.object(restore.input_profiles, "host_keys",
                                                  return_value=[("ssh-ed25519", "private-host-key")]))
        self.clock = self.enterContext(patch.object(restore.time, "monotonic", return_value=100.0))
        self.store = restore.Restore()
        self.path = self.root / "distributed-desktops-waypipe" / "restore.sqlite"
        self.intent = ("pc1", "org.example.Game.desktop", "auto", "app-isolated-pointer")

    def test_schema_modes_and_persistence_without_credentials(self):
        for i, target in enumerate(("current", "app-isolated", "app-isolated-pointer", "game-isolated")):
            app = "Borderlands 2.desktop" if target == "game-isolated" else f"app{i}.desktop"
            self.assertTrue(self.store.remember("pc1", app, "intel", target))
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        for secret in (b"private-user", b"/private/", b"private-host-key", b"10.0.0.1"):
            self.assertNotIn(secret, self.path.read_bytes())
        new = restore.Restore()
        active = set()
        for _ in range(4):
            (job,) = new.due(True, active)
            self.assertTrue(new.valid(*job))
            self.assertEqual(job[2], "intel")
            new.finish(*job[:2])
            active.add(job[:2])
        self.assertEqual(len(active), 4)
        self.assertFalse(new.due(True, active))

    def test_three_of_five_peers_then_reconnect_in_reverse_order(self):
        for host in self.hosts:
            self.assertTrue(self.store.remember(host, *self.intent[1:]))
        new = restore.Restore()
        self.assertFalse(new.due(False, set()))
        self.assertEqual({state for _, _, state in new.rows()}, {"PAUSED"})
        active = set()
        first = new.due(True, active)
        self.assertEqual(len(first), 3)
        self.assertFalse(new.due(True, active))
        for job, error in zip(first, ["HOST_OFFLINE", "SESSION_LOCKED", None]):
            self.assertTrue(new.valid(*job))
            new.finish(*job[:2], error)
            if not error:
                active.add(job[:2])
        second = new.due(True, active)
        self.assertEqual(len(second), 2)
        for job in second:
            self.assertTrue(new.valid(*job))
            new.finish(*job[:2])
            active.add(job[:2])
        self.assertEqual(len(active), 3)
        self.assertFalse(new.due(True, active))
        self.clock.return_value += 2
        for job in reversed(new.due(True, active)):
            new.finish(*job[:2])
            active.add(job[:2])
        self.assertEqual(len(active), 5)
        self.assertEqual({state for _, _, state in new.rows()}, {"ACTIVE"})
        self.assertFalse(new.due(True, active))

    def test_revocation_key_change_and_unknown_outcome_fail_closed(self):
        for host in self.hosts:
            self.store.remember(host, *self.intent[1:])
        new = restore.Restore()
        for job in new.due(True, set(), limit=5):
            host, app, *_ = job
            if host == "pc1":
                self.hosts[host]["permissions"].clear()
            if host == "pc2":
                self.hosts[host]["user"] = "other"
            if host == "pc3":
                self.hosts[host]["waypipe_key"] = "/other/key"
            if host == "pc4":
                self.keys.return_value = [("ssh-ed25519", "other")]
            if host == "pc5":
                new.finish(host, app, "UNKNOWN_OUTCOME")
            else:
                self.assertFalse(new.valid(*job))
                new.finish(host, app, "PAUSED")
        self.assertEqual({state for _, _, state in new.rows()}, {"BLOCKED"})
        self.assertFalse(restore.Restore().due(True, set()))

    def test_forget_while_validating_does_not_resurrect(self):
        self.store.remember(*self.intent)
        (job,) = self.store.due(True, set())
        entered, release = threading.Event(), threading.Event()

        def read_keys(_):
            entered.set()
            release.wait(2)
            return [("ssh-ed25519", "private-host-key")]

        self.keys.side_effect = read_keys
        present = []
        worker = threading.Thread(target=lambda: present.append(self.store.valid(*job)))
        worker.start()
        self.assertTrue(entered.wait(2))
        self.assertTrue(self.store.forget(*job[:2]))
        release.set()
        worker.join(3)
        self.assertEqual(present, [False])
        self.store.finish(*job[:2])
        self.assertFalse(restore.Restore().rows())

    def test_surviving_leader_resists_service_restart_and_pid_reuse(self):
        self.assertTrue(self.store.remember(*self.intent, pid=os.getpid()))
        new = restore.Restore()
        self.assertFalse(new.due(True, set()))
        self.assertEqual(new.rows()[0][2], "ACTIVE")
        with patch.object(restore, "_leader", return_value="different-boot-or-start"):
            self.assertEqual(new.due(True, set()), [self.intent])

    def test_disconnected_retries_pause_and_capped_backoff(self):
        self.store.remember(*self.intent)
        self.store.disconnected(*self.intent[:2])
        self.assertFalse(self.store.due(True, set()))
        for delay in (2, 4, 8, 16, 32, 60, 60):
            self.clock.return_value += delay - 1
            self.assertFalse(self.store.due(True, set()))
            self.clock.return_value += 1
            self.assertEqual(self.store.due(True, set()), [self.intent])
            self.store.finish(*self.intent[:2], "SSH_REFUSED")
        self.clock.return_value += 60
        self.store.due(True, set())
        self.store.due(False, set())
        self.assertFalse(self.store.valid(*self.intent))
        self.store.finish(*self.intent[:2], "PAUSED")
        self.assertEqual(self.store.due(True, set()), [self.intent])

    def test_transient_reader_error_and_failed_deletion(self):
        self.store.remember(*self.intent)
        key = self.intent[:2]
        self.store.due(True, set())
        with patch.object(restore.input_profiles, "host_keys", side_effect=OSError):
            self.assertFalse(self.store.valid(*self.intent))
        self.store.finish(*key, "PAUSED")
        self.assertFalse(self.store.due(True, set()))
        self.clock.return_value += 2
        self.assertEqual(self.store.due(True, set()), [self.intent])
        with patch.object(self.store, "_write", return_value=False):
            self.assertFalse(self.store.forget(*key))
        self.assertFalse(self.store.valid(*self.intent))
        self.assertEqual(self.store.rows(), [(*key, "BLOCKED")])
        self.assertTrue(self.store.forget(*key))
        self.assertFalse(restore.Restore().rows())

    def test_unapproved_targets_and_storage(self):
        for target in ("window-direct", "window-isolated", "restart-steam", "restart-steam-plain",
                       "game-isolated", "snapshot", "run-this-command"):
            self.assertFalse(self.store.remember(*self.intent[:3], target))
        self.assertFalse(self.store.remember("pc1", "../bad.desktop", "intel", "current"))
        self.assertFalse(self.store.remember("pc1", "ok.desktop", "invalid", "current"))
        with patch.dict(os.environ, DD_SIMULATE="1"):
            self.assertFalse(restore.Restore().remember(*self.intent))
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA user_version=2")
        self.assertFalse(restore.Restore().remember(*self.intent))
        self.path.unlink()
        victim = self.root / "outside"
        victim.write_bytes(b"do not modify")
        self.path.symlink_to(victim)
        self.assertFalse(restore.Restore().remember(*self.intent))
        self.assertEqual(victim.read_bytes(), b"do not modify")
