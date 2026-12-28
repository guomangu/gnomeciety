import base64
import json
import os
import tempfile
import unittest
from unittest.mock import patch, AsyncMock

from dd import backend, core, pairing


class Inbox(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home, XDG_CONFIG_HOME=home,
            XDG_RUNTIME_DIR=home, DD_SIMULATE="0", DD_PEER_ID="pc",
            SSH_CONNECTION="10.0.0.1 1200 10.0.0.2 22"))
        self.config = dict(schema=1, hosts={}, peer_permissions={"pc": ["catalog.list"]})
        core.save_config(self.config)
        data = b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + bytes(range(32))
        key = "ssh-ed25519 " + base64.b64encode(data).decode()
        self.raw = json.dumps(dict(v=1, source="10.0.0.1", control=key, waypipe=None))
        self.request = dict(v=1, id="test", op="pair.request", invitation=self.raw)

    def pending(self):
        return pairing.run("list", {})["pending"]

    def test_submit_no_grant_expiry_and_decline(self):
        self.assertTrue(backend._dispatch(self.request)["queued"])
        self.assertEqual(core.config(), self.config)
        first, = self.pending()
        backend._dispatch(self.request)
        second, = self.pending()
        pairing.run("dismiss", first)
        self.assertEqual(self.pending(), [second])
        self.assertFalse((core._file().parents[1] / ".ssh/authorized_keys").exists())
        pairing.run("dismiss", second)
        self.assertEqual(self.pending(), [])
        with patch("dd.inbox.time.time", return_value=1):
            backend._dispatch(self.request)
        self.assertEqual(self.pending(), [])
        with self.assertRaisesRegex(ValueError, "STALE_INVITATION"):
            pairing.run("accept", dict(second, allow_shell=False, permissions=["catalog.list"],
                                       **pairing.run("inspect", second)))

    def test_untrusted_source(self):
        for env in [dict(SSH_CONNECTION=""), dict(SSH_CONNECTION="10.0.0.9 42 10.0.0.2 22"),
                    dict(DD_PEER_ID="untrusted")]:
            with patch.dict(os.environ, **env), self.assertRaises(ValueError):
                backend._dispatch(self.request)
        self.assertEqual(self.pending(), [])

    def test_client(self):
        host = dict(permissions=["catalog.list"])
        with patch.object(core, "hosts", return_value={"pc": host}), patch.object(
                backend, "_ssh", return_value=["test"]), patch.object(
                backend, "_exchange", AsyncMock(return_value={"queued": True})) as exchange:
            self.assertTrue(pairing.run("send", dict(host="pc", invitation=self.raw))["queued"])
            self.assertEqual(exchange.await_args.args[1]["op"], "pair.request")
            host["wan_enabled"] = True
            with self.assertRaisesRegex(ValueError, "DENIED"):
                pairing.run("send", dict(host="pc", invitation=self.raw))
            exchange.assert_awaited_once()
