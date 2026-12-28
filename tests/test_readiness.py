import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dd import readiness


class Readiness(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.key = Path(root) / "identity"
        self.key.touch(mode=0o600)
        self.host = dict(address="192.168.250.2", permissions=["catalog.list"],
                         control_key=str(self.key))
        self.enterContext(patch.object(readiness.core, "hosts", return_value={"pc": self.host}))
        self.enterContext(patch.object(readiness.shutil, "which", return_value="/usr/bin/ssh"))
        self.known = self.enterContext(patch.object(readiness, "known_host", return_value="listed"))
        self.route = self.enterContext(patch.object(readiness.backend, "_ssh"))
        self.call = self.enterContext(patch.object(readiness.backend, "call"))

    def test_passive(self):
        report = readiness.inspect("pc")
        self.assertTrue(report["ready"])
        self.assertNotIn(self.host["address"], json.dumps(report))
        self.assertNotIn(str(self.key), json.dumps(report))
        self.call.assert_not_called()

    def test_identity_and_route(self):
        self.key.chmod(0o644)
        self.route.side_effect = ValueError("ROUTE_MISMATCH")
        self.known.return_value = "missing"
        report = readiness.inspect("pc", True)
        self.assertFalse(report["ready"])
        self.assertEqual(report["checks"]["control_key"], "unsafe")
        self.assertEqual(report["checks"]["transport"], "unavailable")
        self.call.assert_not_called()

    def test_alias(self):
        alias = self.key.with_name("duplicate")
        os.link(self.key, alias)
        self.host.update(waypipe_key=str(alias), permissions=["app.prepare"])
        report = readiness.inspect("pc", True)
        self.assertEqual(report["checks"]["waypipe_key"], "shared_identity")
        self.call.assert_not_called()

    def test_missing_permissions(self):
        self.call.return_value = {"ok": True, "capabilities": ["app.prepare", "private"]}
        report = readiness.inspect("pc", True)
        self.assertEqual(report["missing"], ["catalog.list"])
        self.assertFalse(report["ready"])
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual(self.call.call_args.args[1]["op"], "status")

    def test_redaction(self):
        self.call.side_effect = ValueError("sensitive data")
        report = readiness.inspect("pc", True)
        self.assertEqual(report["error"], "UNKNOWN_OUTCOME")
        self.assertNotIn("sensitive", json.dumps(report))


class StdioIntegration(unittest.TestCase):
    def test_two_processes_without_network(self):
        """Run actual planner, exchange, peer and config with a local SSH stand-in."""
        import subprocess
        from dd import backend
        if not backend._planner().is_file():
            self.skipTest("make native requis")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = Path("distributed-desktops").resolve()
            config = root / "distributed-desktops"
            config.mkdir()
            key = root / "key with spaces"
            key.touch(mode=0o600)
            host = dict(name="Test", address="192.168.250.2", user="demo", interface="eth0",
                        permissions=["catalog.list"], control_key=str(key))
            data = dict(schema=1, hosts={"pc": host}, peer_permissions={"local": ["catalog.list"]})
            (root / ".ssh").mkdir()
            (root / ".ssh/known_hosts").touch()
            scripts = {
                "ip": "echo '[{\"dev\":\"eth0\"}]'",
                "ssh-keygen": "exit 0",
                "ssh": 'exec "$DD_BINARY" peer --stdio',
            }
            for name, script in scripts.items():
                path = root / name
                path.write_text("#!/bin/sh\n" + script + "\n")
                path.chmod(0o700)
            env = dict(PATH=tmp, HOME=tmp, XDG_CONFIG_HOME=tmp, XDG_RUNTIME_DIR=tmp,
                       DD_BINARY=str(binary), DD_PEER_ID="local")
            # A virtual test interface is allowed only on an explicitly selected private route.
            host["wan_enabled"] = True
            (config / "config.json").write_text(json.dumps(data))
            def check():
                return subprocess.run([binary, "check-host", "pc", "--connect"], env=env,
                                      capture_output=True, text=True, timeout=10)
            result = check()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["effective"], ["catalog.list"])
            data["peer_permissions"].clear()
            (config / "config.json").write_text(json.dumps(data))
            result = check()
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["error"], "MISSING_PERMISSIONS")
