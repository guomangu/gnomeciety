"""Regression: a successful build or a zero exit from DNF is not an installed CLI."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify
import publication
from zipfile import ZipFile
import json


class PublicationTests(unittest.TestCase):
    def audit(self, source="export default class Example {}", **overrides):
        with TemporaryDirectory() as folder:
            archive = Path(folder) / "test.zip"
            meta = {"uuid": "demo@project.test", "name": "Demo", "shell-version": ["51"],
                    "description": "Test", "settings-schema": "org.test.demo",
                    "gettext-domain": "demo", "url": "https://project.test/issues", **overrides}
            with ZipFile(archive, "w") as package:
                package.writestr("metadata.json", json.dumps(meta))
                package.writestr("extension.js", source)
                package.writestr("schemas/org.test.demo.gschema.xml", "<schemalist/>")
                package.writestr("LICENSE", "Test")
            return publication.audit(archive, public=True)

    def test_reject_missing_modules_and_schema(self):
        self.assertEqual(self.audit(), [])
        self.assertTrue(self.audit("import {X} from './missing.js';"))
        self.assertTrue(self.audit(**{"settings-schema": "missing"}))

    def test_reject_invalid_metadata_and_fixtures(self):
        for key, value in [("url", "https://"), ("uuid", "test@example.org"),
                           ("name", " "), ("shell-version", [])]:
            self.assertTrue(self.audit(**{key: value}))
        self.assertTrue(self.audit("const ip = '192.168.1.4';"))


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

    def test_user_zip_and_pending_update_shadow_system_extension(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_DATA_HOME": tmp}):
            verify.check_user_extensions()
            for sub in ("extensions", "extension-updates"):
                folder = Path(tmp) / "gnome-shell" / sub / verify.extension_id()
                folder.mkdir(parents=True)
                with self.assertRaisesRegex(SystemExit, "Copie utilisateur"):
                    verify.check_user_extensions()
                self.assertTrue(folder.is_dir())
                folder.rmdir()

    def test_bad_digest_prevents_install(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.rpm"
            path.write_bytes(b"test")
            (path.parent / "SHA256SUMS").write_text("0" * 64 + "  test.rpm\n")
            with patch.object(verify.subprocess, "run") as run, self.assertRaisesRegex(
                    SystemExit, "Empreinte"):
                verify.install(path)
            run.assert_not_called()

    def local_rpm(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "test.rpm"
        path.write_bytes(b"test")
        digest = verify.hashlib.sha256(path.read_bytes()).hexdigest()
        (path.parent / "SHA256SUMS").write_text(digest + "  test.rpm\n")
        return path

    def test_transaction_rechecked(self):
        path = self.local_rpm()
        for online in (None, "0", "yes", "1"):
            with self.subTest(online=online), patch.dict(os.environ, {}, clear=True):
                if online is not None:
                    os.environ["DD_DNF_ONLINE"] = online
                with patch.object(verify, "validate") as validate, patch.object(verify.subprocess, "run") as run, \
                        patch.object(verify, "installed", side_effect=SystemExit("old")) as installed, \
                        self.assertRaisesRegex(SystemExit, "old"):
                    verify.install(path)
                options = [] if online == "1" else ["--disablerepo=*"]
                validate.assert_called_once_with(path)
                run.assert_called_once_with(["sudo", "dnf", *options, "install", str(path)], check=True)
                installed.assert_called_once_with()

    def test_failure_never_retries_online(self):
        path = self.local_rpm()
        error = verify.subprocess.CalledProcessError(1, "dnf")
        with patch.dict(os.environ, {}, clear=True), patch.object(verify, "validate"), \
                patch.object(verify.subprocess, "run", side_effect=error) as run, \
                patch.object(verify, "installed") as installed, \
                self.assertRaises(verify.subprocess.CalledProcessError):
            verify.install(path)
        run.assert_called_once_with(["sudo", "dnf", "--disablerepo=*", "install", str(path)], check=True)
        installed.assert_not_called()


if __name__ == "__main__":
    unittest.main()
