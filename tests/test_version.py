"""Version discovery without network, hardware or access to the user's profiles."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dd import __version__, cli, doctor, readiness


CLI = Path(__file__).resolve().parents[1] / "distributed-desktops"


class VersionTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.enterContext(patch.dict(os.environ, clear=True, HOME=tmp, PATH=tmp,
                                     XDG_CONFIG_HOME=tmp, XDG_RUNTIME_DIR=tmp))

    def test_version(self):
        result = subprocess.check_output([CLI, "--version"], text=True)
        self.assertRegex(__version__, r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertEqual(result.strip(), f"distributed-desktops {__version__}")

    def test_doctor_json(self):
        with (patch.object(doctor, "preflight", return_value=None),
              patch.object(doctor, "graphics", return_value=([], 0)),
              patch.object(doctor, "run", return_value=None),
              patch.object(sys, "argv", [str(CLI), "doctor", "--json"]),
              redirect_stdout(StringIO()) as output):
            self.assertEqual(cli.main(), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["version"], __version__)
        self.assertEqual(report["installation"], "checkout")
        self.assertNotIn(str(CLI.parent), output.getvalue())

    def test_installation_categories(self):
        for path, category in [
            (Path("/usr/libexec/distributed-desktops"), "system"),
            (Path.home() / ".local/libexec/distributed-desktops", "user"),
            (CLI.parent, "checkout"), (Path.home(), "other"),
        ]:
            with self.subTest(category=category), patch.object(doctor, "__file__", path / "dd/doctor.py"):
                self.assertEqual(doctor.installation(), category)

    def test_status_wire_version(self):
        query = dict(v=1, id="req", op="status")
        response = json.loads(subprocess.check_output(
            [CLI, "peer", "--stdio"], input=json.dumps(query) + "\n", text=True))
        self.assertTrue(response["ok"])
        self.assertEqual(response["v"], 1)
        self.assertEqual(response["version"], __version__)

    def test_connect_simulated(self):
        os.environ["DD_SIMULATE"] = "1"
        report = json.loads(subprocess.check_output([CLI, "check-host", "acer", "--connect"]))
        self.assertEqual(report["peer"], "simulated")
        self.assertEqual(report["peer_version"], __version__)
        self.assertNotIn("peer_version", readiness.inspect("acer"))

    def test_legacy_and_malformed_version(self):
        os.environ["DD_SIMULATE"] = "1"
        for fields, expected in [({}, None), ({"version": "0.4.0"}, "0.4.0"),
                                 ({"version": "0.4.0\nprivate"}, None),
                                 ({"version": ["private"]}, None)]:
            response = dict(ok=True, capabilities=sorted(readiness.REMOTE), **fields)
            with self.subTest(fields=fields), patch.object(readiness.backend, "call", return_value=response):
                report = readiness.inspect("acer", connect=True)
                self.assertTrue(report["ready"])
                self.assertEqual(report["peer_version"], expected)
                self.assertNotIn("private", json.dumps(report))
