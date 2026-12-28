"""Resolve synthetic Desktop Entries in a fresh Gio environment, without execution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RESOLVE = """
import json, sys
from dd.catalog_launch import resolve
try:
    print(json.dumps(resolve(sys.argv[1])))
except ValueError as exc:
    print(json.dumps(str(exc)))
"""


class CatalogLaunch(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd())))
        self.entry = self.root / "applications" / "example.desktop"
        self.entry.parent.mkdir()
        self.cwd = self.root / "Working directory"
        self.cwd.mkdir()

    def resolve(self, command="/bin/echo", extra="", identity="example.desktop"):
        self.entry.write_text(
            "[Desktop Entry]\nType=Application\nName=Test ; $HOME\nIcon=demo-icon\n"
            f"Path={self.cwd}\nExec={command}\n{extra}\n", encoding="utf-8")
        env = dict(HOME=str(self.root), XDG_DATA_HOME=str(self.root),
                   XDG_DATA_DIRS=str(self.root / "empty"), XDG_CURRENT_DESKTOP="GNOME",
                   PATH="/usr/bin", LANG="C.UTF-8")
        output = subprocess.check_output(
            [sys.executable, "-B", "-c", RESOLVE, identity],
            cwd=Path(__file__).resolve().parents[1], env=env, timeout=5)
        return json.loads(output)

    def test_desktop_fields_and_working_directory(self):
        for field in ("%f", "%F", "%u", "%U"):
            with self.subTest(field=field):
                argv, cwd = self.resolve('/bin/echo "quoted argument" %i %c %k %% ' + field)
                self.assertEqual(argv, ["/bin/echo", "quoted argument", "--icon", "demo-icon",
                                        "Test ; $HOME", str(self.entry), "%"])
                self.assertEqual(cwd, str(self.cwd))

    def test_visibility_and_exact_id(self):
        for extra in ["Hidden=true", "NoDisplay=true", "OnlyShowIn=KDE;"]:
            with self.subTest(extra=extra):
                self.assertIn(self.resolve(extra=extra), ["APP_NOT_FOUND", "UNSUPPORTED_APP"])
        for identity in ["missing.desktop", "../example.desktop", "example", str(self.entry)]:
            with self.subTest(identity=identity):
                self.assertIn(self.resolve(identity=identity), ["APP_NOT_FOUND", "UNSUPPORTED_APP"])

    def test_unsupported_launchers(self):
        self.assertEqual(self.resolve(extra="Terminal=true"), "UNSUPPORTED_APP")
        for command in ['/bin/sh -c "echo demo"', '/usr/bin/env sh -c "echo demo"', '/bin/echo %Z']:
            with self.subTest(command=command):
                self.assertEqual(self.resolve(command), "UNSUPPORTED_APP")
