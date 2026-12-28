"""Hermetic CLI tests for the host editor used by GNOME preferences."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dd import core


CLI = Path(__file__).resolve().parents[1] / "distributed-desktops"


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, clear=True, HOME=tmp.name, PATH="/usr/bin",
                         XDG_RUNTIME_DIR=tmp.name, XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.host = dict(name="Bureau privé", address="192.168.250.2",
                         interface="eth0", user="demo", permissions=["catalog.list"],
                         control_key="/keys/control")
        self.initial = dict(schema=1, hosts={"existing": self.host},
                            peer_permissions={"incoming": ["workspace.activate"]})
        core.save_config(self.initial)

    def cli(self, *args, data=""):
        return subprocess.run([CLI, *args], input=data, text=True,
                              capture_output=True, timeout=6)

    def success(self, *args, data=""):
        result = self.cli(*args, data=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_create_edit_and_list(self):
        host = dict(self.host, name="Atelier")
        for flags in ([], ["--replace"]):
            host["name"] += " A"
            reply = self.success("save-host", "new", *flags, data=json.dumps(host))
            self.assertTrue(reply["saved"])
            expected = dict(self.initial["hosts"], new=host)
            self.assertEqual(self.success("profiles"), {"hosts": expected})
            self.assertEqual(core.config(), dict(self.initial, hosts=expected))

    def test_blank_waypipe_entry(self):
        for blank in ("", "  "):
            host = dict(self.host, waypipe_key=blank)
            self.success("save-host", "existing", "--replace", data=json.dumps(host))
            self.assertEqual(core.config(), self.initial)
            host["permissions"] = ["app.prepare"]
            failure = self.cli("save-host", "existing", "--replace", data=json.dumps(host))
            self.assertNotEqual(failure.returncode, 0)
            self.assertEqual(core.config(), self.initial)

    def test_rejections_leave_configuration_intact(self):
        host = json.dumps(self.host)
        for args, data, error in [
            (["existing"], host, "HOST_EXISTS"),
            (["missing", "--replace"], host, "HOST_NOT_CONFIGURED"),
            (["new"], '{"private-marker":', None),
            (["new"], json.dumps(dict(self.host, password="private-marker")), "INVALID_CONFIG"),
            (["new"], json.dumps(dict(self.host, address="203.0.113.2")), "ROUTE_MISMATCH"),
        ]:
            with self.subTest(args=args, error=error):
                reply = self.cli("save-host", *args, data=data)
                self.assertNotEqual(reply.returncode, 0)
                self.assertEqual(reply.stdout, "")
                self.assertNotIn("private-marker", reply.stderr)
                self.assertRegex(reply.stderr.strip(), r"^[A-Z_]+$")
                if error:
                    self.assertEqual(reply.stderr.strip(), error)
                self.assertEqual(core.config(), self.initial)

    def test_simulation_cannot_save(self):
        with patch.dict(os.environ, DD_SIMULATE="1"):
            with self.assertRaisesRegex(ValueError, "DENIED"):
                core.save_host("new", self.host)
            result = self.cli("save-host", "new", data=json.dumps(self.host))
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr.strip(), "DENIED")
        self.assertEqual(core.config(), self.initial)

    def test_concurrent_writes(self):
        ids = ["one", "two", "three", "one", "one"]
        def save(identity):
            try:
                core.save_host(identity, self.host)
                return "saved"
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            results = list(pool.map(save, ids))
        self.assertCountEqual(results, ["saved"] * 3 + ["HOST_EXISTS"] * 2)
        expected = {**self.initial["hosts"], **dict.fromkeys(ids, self.host)}
        self.assertEqual(core.config(), dict(self.initial, hosts=expected))
