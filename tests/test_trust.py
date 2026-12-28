import base64
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dd import trust


def key(byte):
    wire = b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + bytes([byte]) * 32
    return trust.parse("ssh-ed25519 " + base64.b64encode(wire).decode())


class Trust(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=root, DD_SIMULATE="0"))
        self.enterContext(patch.object(trust.core, "hosts", return_value={"pc": {"address": "10.1.2.3"}}))
        self.data = dict(host="pc", address="10.1.2.3", **key(1))
        self.path = Path(root) / ".ssh/known_hosts"

    def test_pin_is_idempotent_and_never_replaces(self):
        self.path.parent.mkdir()
        self.path.write_text("10.1.2.4 " + key(2)["key"])
        self.assertTrue(trust.pin(self.data)["added"])
        before = self.path.read_bytes()
        self.assertFalse(trust.pin(self.data)["added"])
        with self.assertRaisesRegex(ValueError, "HOST_KEY_CHANGED"):
            trust.pin(dict(self.data, **key(3)))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(before.splitlines()), 2)

    def test_refuse_invalid_inputs(self):
        for changes in (dict(key="private"), dict(address="10.1.2.5"),
                        dict(fingerprint="wrong"), dict(key=self.data["key"] + "\nextra")):
            with self.assertRaises(ValueError):
                trust.pin(dict(self.data, **changes))
        self.assertFalse(self.path.exists())

    def test_initial(self):
        self.assertTrue(trust.pin(self.data)["added"])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
