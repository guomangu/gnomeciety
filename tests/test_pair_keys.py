"""Exercise only disposable identities, never a user's SSH directory."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dd import pair_keys as keys


@unittest.skipIf(os.geteuid() == 0, "Pairing refuses root")
class PairKeys(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.enterContext(patch.dict(os.environ, clear=True, HOME=root, PATH="/usr/bin",
                                     XDG_CONFIG_HOME=root, XDG_RUNTIME_DIR=root,
                                     XDG_CACHE_HOME=root, TMPDIR=root))
        self.home = Path(root)
        self.assertEqual(Path.home(), self.home)
        self.ssh = self.home / ".ssh"
        self.auth = self.ssh / "authorized_keys"
        self.source = "192.168.250.1"

    def test_full_pairing_requires_both_managed_keys_at_same_address(self):
        control = keys.ensure('pc', 'control')[1]
        shell = keys.ensure('pc', 'waypipe')[1]
        keys.authorize('pc', self.source, control, shell)
        self.assertEqual(keys.control_binding('pc', full=True), keys.control_binding('pc'))
        saved = self.auth.read_bytes()
        self.auth.write_bytes(saved.replace(self.source.encode(), b'192.168.250.2', 1))
        with self.assertRaises(ValueError):
            keys.control_binding('pc', full=True)
        self.auth.write_bytes(saved)
        keys.revoke('pc', waypipe_only=True)
        with self.assertRaises(ValueError):
            keys.control_binding('pc', full=True)

    def test_creation_reuse_and_fingerprint(self):
        path, public = keys.ensure("pc", "control")
        self.assertEqual(Path(path).parent, self.ssh)
        self.assertEqual(Path(path).stat().st_mode & 0o777, 0o600)
        before = Path(path).stat()
        self.assertEqual(keys.ensure("pc", "control"), (path, public))
        after = Path(path).stat()
        self.assertEqual((before.st_ino, before.st_mtime_ns), (after.st_ino, after.st_mtime_ns))
        expected = subprocess.check_output(
            ["/usr/bin/ssh-keygen", "-lf", path + ".pub", "-E", "sha256"], text=True)
        self.assertEqual(keys.fingerprint(public), expected.split()[1])
        for invalid in ["ssh-ed25519 invalid", public + "\n" + public, "ssh-ed25519 " + "A"*68]:
            with self.assertRaisesRegex(ValueError, "INVALID_KEY"):
                keys.fingerprint(invalid)

    def test_existing_public_file_not_overwritten(self):
        self.ssh.mkdir(mode=0o700)
        target = self.ssh / "distributed-desktops-control-pc"
        public = Path(str(target) + ".pub")
        public.write_text("existing")
        with self.assertRaises((FileExistsError, ValueError)):
            keys.ensure("pc", "control")
        self.assertEqual(public.read_text(), "existing")
        self.assertFalse(target.exists())

    def test_mismatched_pair(self):
        path, _ = keys.ensure("pc", "control")
        _, other = keys.ensure("pc", "waypipe")
        Path(path + ".pub").write_text(other)
        with self.assertRaisesRegex(ValueError, "INVALID_KEY"):
            keys.ensure("pc", "control")

    def test_conflicting_authorizations_preserve_file(self):
        _, control = keys.ensure("pc", "control")
        _, other = keys.ensure("other", "control")
        self.assertTrue(keys.authorize("pc", self.source, control))
        self.assertFalse(keys.authorize("pc", self.source, control))
        before = self.auth.read_bytes()
        self.assertIn(b'from="192.168.250.1",restrict,command="DD_PEER_ID=pc ', before)
        for args in [("pc", self.source, other), ("other", self.source, control),
                     ("pc", self.source, control, control), ("pc", "192.168.250.2", control)]:
            with self.assertRaisesRegex(ValueError, "KEY_CONFLICT"):
                keys.authorize(*args)
            self.assertEqual(self.auth.read_bytes(), before)

    def test_control_source_is_bound_to_peer(self):
        _, key = keys.ensure("dell", "control")
        keys.authorize("dell", self.source, key)
        before = self.auth.read_bytes()
        self.assertEqual(keys.control_source("dell"), self.source)
        with self.assertRaisesRegex(ValueError, "SOURCE_UNAVAILABLE"):
            keys.control_source("another")
        self.assertEqual(before, self.auth.read_bytes())

    def test_selective_revoke(self):
        _, control = keys.ensure("pc", "control")
        _, waypipe = keys.ensure("pc", "waypipe")
        _, other = keys.ensure("other", "control")
        _, external = keys.ensure("external", "control")
        foreign = b"# unrelated\xff\n" + external.encode() + b" distributed-desktops-control-pc\n"
        self.auth.write_bytes(foreign)
        self.auth.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "KEY_CONFLICT"):
            keys.authorize("pc", self.source, control)
        self.assertFalse(keys.revoke("pc"))
        self.assertEqual(self.auth.read_bytes(), foreign)
        foreign = foreign.replace(b"distributed-desktops-control-pc", b"external")
        self.auth.write_bytes(foreign)
        keys.authorize("other", self.source, other)
        before = self.auth.read_bytes()
        keys.authorize("pc", self.source, control, waypipe)
        self.assertIn(waypipe.encode(), self.auth.read_bytes())
        self.assertTrue(keys.revoke("pc", waypipe_only=True))
        self.assertNotIn(waypipe.encode(), self.auth.read_bytes())
        self.assertIn(control.encode(), self.auth.read_bytes())
        self.assertTrue(keys.revoke("pc"))
        self.assertFalse(keys.revoke("pc"))
        self.assertEqual(self.auth.read_bytes(), before)
        self.assertTrue(keys.revoke("other"))
        self.assertEqual(self.auth.read_bytes(), foreign)

    def test_symlinks_not_followed(self):
        path, control = keys.ensure("pc", "control")
        target = self.home / "unrelated"
        target.write_text("unchanged")
        self.auth.symlink_to(target)
        with self.assertRaises((ValueError, OSError)):
            keys.authorize("pc", self.source, control)
        with self.assertRaises((ValueError, OSError)):
            keys.revoke("pc")
        self.assertTrue(self.auth.is_symlink())
        alias = self.ssh / "alias"
        alias.symlink_to(path)
        Path(str(alias) + ".pub").symlink_to(path + ".pub")
        with self.assertRaisesRegex(ValueError, "DENIED"):
            keys.ensure("pc", "control", str(alias))
        self.assertEqual(target.read_text(), "unchanged")

    def test_existing_encrypted_identity(self):
        path = self.home / "encrypted"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N",
                        "ephemeral-test", "-C", "fixture", "-f", path], check=True)
        key = keys.ensure("pc", "control", str(path))[1]
        self.assertTrue(Path(str(path) + ".pub").read_text().startswith(key))
        _, other = keys.ensure("pc", "waypipe")
        Path(str(path) + ".pub").write_text(other)
        with self.assertRaisesRegex(ValueError, "INVALID_KEY"):
            keys.ensure("pc", "control", str(path))

    def test_no_new_shell_on_config_failure(self):
        import json
        from dd import pairing, core
        _, control = keys.ensure("pc", "control")
        _, waypipe = keys.ensure("pc", "waypipe")
        keys.authorize("pc", self.source, control)
        original = self.auth.read_bytes()
        invite = json.dumps(dict(v=1, source=self.source, control=control, waypipe=waypipe))
        payload = dict(peer="pc", invitation=invite, allow_shell=True,
                       permissions=["app.prepare"], **pairing.run("inspect", {"invitation": invite}))
        replace = os.replace

        def fail_config(src, dest):
            if Path(dest) == core._file():
                raise OSError("write failed")
            return replace(src, dest)

        with patch("os.replace", side_effect=fail_config), self.assertRaises(OSError):
            pairing.run("accept", payload)
        self.assertEqual(self.auth.read_bytes(), original)
