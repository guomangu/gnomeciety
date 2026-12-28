"""No live session, SSH or keyring needed."""
import asyncio
import io
import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, core, rdp_sync as sync


class Refresh(unittest.TestCase):
    host = dict(address="10.2.0.4", user="test", interface="eth0",
                control_key="/test", permissions=["workspaces.list"])
    q = dict(v=1, op="display.connect", id="example")
    pair = ["test", "synthetic-only"]

    def test_binding(self):
        pin = sync.target("peer", self.host)
        for key in ("address", "user", "interface", "control_key"):
            self.assertNotEqual(pin, sync.target("peer", dict(self.host, **{key: "other"})))
        for flag in ("simulated", "wan_enabled"):
            with self.assertRaises(ValueError):
                sync.target("peer", dict(self.host, **{flag: True}))
        with patch.object(core, "hosts", return_value={"peer": self.host}), patch.object(sync, "settings") as s:
            s.return_value.get_strv.return_value = []
            with self.assertRaisesRegex(ValueError, "PROFILE_CHANGED"):
                sync.outgoing("peer", self.host)

    def test_ssh(self):
        for allow in (False, True):
            proc = Mock(returncode=0, communicate=AsyncMock())
            proc.stdin.drain = AsyncMock()
            proc.stdout.readline = AsyncMock(side_effect=[
                backend._line(dict(v=1, id="hello", ok=True,
                                   capabilities=["display.connect"] + ["display.sync"] * allow)),
                backend._line(dict(v=1, id="example", ok=True))])
            with patch.object(asyncio, "create_subprocess_exec", return_value=proc), \
                    patch.object(backend.secrets, "token_hex", return_value="hello"), \
                    patch.object(sync, "outgoing", return_value=self.pair) as read:
                task = backend._exchange([], self.q, ("peer", self.host))
                if allow:
                    asyncio.run(task)
                    self.assertEqual(json.loads(proc.stdin.write.call_args.args[0])["rdp"], self.pair)
                    self.assertNotIn("rdp", self.q)
                else:
                    with self.assertRaisesRegex(ValueError, "PEER_UPGRADE_REQUIRED"):
                        asyncio.run(task)
                    read.assert_not_called()
                    self.assertEqual(proc.stdin.write.call_count, 1)

    def test_never_cache(self):
        raw = backend._line(dict(self.q, rdp=self.pair))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_RUNTIME_DIR=tmp,
                DD_PEER_ID="source"), patch.object(core, "peer_permissions", return_value=["workspaces.list"]), \
                patch.object(backend.sys, "stdin", buffer=io.BytesIO(raw * 2)), \
                patch.object(backend.sys, "stdout", buffer=io.BytesIO()) as out, \
                patch.object(sync, "save") as save, \
                patch("dd.display_link.receive", return_value={"state": "START_REQUESTED"}):
            backend.peer()
            save.assert_called_once_with(self.pair)
            self.assertNotIn(self.pair[1].encode(), out.buffer.getvalue())
            with core._db() as db:
                self.assertNotIn(self.pair[1], str(db.execute("SELECT * FROM requests").fetchall()))

    def test_only_correct_profile(self):
        with patch.object(sync, "profile", return_value=("/test.remmina", "test")), \
                patch.object(sync, "_secret") as secret:
            api = secret.return_value
            for bad in ([], ["other", "sample"], ["test", ""], ["test", "a" * 1025]):
                with self.assertRaises(ValueError):
                    sync.save(bad)
            api.password_store_sync.assert_not_called()
            sync.save(self.pair)
            self.assertEqual(api.password_store_sync.call_args.args[1],
                             {"filename": "/test.remmina", "key": "password"})
            api.password_store_sync.side_effect = ValueError(self.pair[1])
            with self.assertRaisesRegex(ValueError, "^RDP_KEYRING$"):
                sync.save(self.pair)

    def test_locked_peer(self):
        with patch("dd.display_link.origin", return_value=("source", "10.2.0.1")), \
                patch.object(backend, "_session_bus") as bus, patch.object(sync, "_secret") as secret:
            bus.return_value.call_sync.side_effect = sync.GLib.Error("locked")
            with self.assertRaises(ValueError):
                sync.prepare()
            secret.assert_not_called()

    def test_desktop_sharing_variant(self):
        host = self.host
        with patch.object(core, "hosts", return_value={"peer": host}), \
                patch.object(sync, "settings") as prefs, patch.object(sync, "_secret") as api, \
                patch.object(sync.Gio, "Settings") as settings:
            prefs.return_value.get_strv.return_value = [sync.target("peer", host)]
            settings.new_full.return_value.get_boolean.return_value = True
            lookup = api.return_value.password_lookup_sync
            lookup.return_value = "{'username': <'test'>, 'password': <'synthetic-only'>}"
            self.assertEqual(sync.outgoing("peer", host), self.pair)
            for lookup.return_value in (None, "invalid", "{'username': <'test'>}"):
                with self.assertRaisesRegex(ValueError, "^RDP_KEYRING$"):
                    sync.outgoing("peer", host)
