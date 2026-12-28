"""Regression: a successful build or a zero exit from DNF is not an installed CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify


class VerificationTests(unittest.TestCase):
    def test_old_rpm(self):
        with patch.object(verify, "output", return_value="0.4.0"), self.assertRaisesRegex(
                SystemExit, "diffère"):
            verify.installed()

    def test_wrong_path(self):
        with patch.object(verify, "output", return_value=verify.VERSION), patch.object(
                verify.shutil, "which", return_value=None), self.assertRaisesRegex(SystemExit, "PATH"):
            verify.installed()

    def test_missing_command(self):
        with patch.object(verify, "output", side_effect=[
                f"{verify.NAME} {verify.VERSION}", "distributed-desktops workspace-access", ""]), \
                self.assertRaisesRegex(SystemExit, "switch"):
            verify.cli(Path("cli"))

    def test_bad_digest_prevents_install(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.rpm"
            path.write_bytes(b"test")
            (path.parent / "SHA256SUMS").write_text("0" * 64 + "  test.rpm\n")
            with patch.object(verify.subprocess, "run") as run, self.assertRaisesRegex(
                    SystemExit, "Empreinte"):
                verify.install(path)
            run.assert_not_called()

    def test_transaction_rechecked(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.rpm"
            path.write_bytes(b"test")
            digest = verify.hashlib.sha256(path.read_bytes()).hexdigest()
            (path.parent / "SHA256SUMS").write_text(digest + "  test.rpm\n")
            with patch.object(verify, "validate"), patch.object(verify.subprocess, "run") as run, \
                    patch.object(verify, "installed", side_effect=SystemExit("old")) as installed, \
                    self.assertRaisesRegex(SystemExit, "old"):
                verify.install(path)
            run.assert_called_once_with(["sudo", "dnf", "install", str(path)], check=True)
            installed.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
