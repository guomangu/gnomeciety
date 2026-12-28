"""Workspace consent changes are local, directional and scoped to one peer."""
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


class WorkspaceAccess(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ, clear=True, HOME=tmp.name, PATH="/usr/bin",
                                     XDG_RUNTIME_DIR=tmp.name, XDG_CONFIG_HOME=tmp.name))
        grants = ["catalog.list", "workspaces.list"]
        host = dict(name="Demo", address="192.168.250.2", interface="eth0",
                    user="demo", control_key="/keys/control", permissions=grants)
        self.initial = dict(schema=1, hosts={"shared": host, "other": host},
                            peer_permissions={"shared": grants, "other": grants})
        core.save_config(self.initial)

    def cli(self, direction, action, identity="shared", error=None):
        result = subprocess.run([CLI, "workspace-access", direction, identity, action],
                                capture_output=True, text=True, timeout=5)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr.strip(), error)
            self.assertEqual(result.stdout, "")
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_directional_and_idempotent(self):
        for direction in ["incoming", "outgoing"]:
            for action, enabled, changed in [
                ("show", False, False), ("allow", True, True), ("allow", True, False),
                ("show", True, False), ("deny", False, True), ("deny", False, False),
            ]:
                with self.subTest(direction=direction, action=action, changed=changed):
                    result = self.cli(direction, action)
                    self.assertEqual(result, dict(direction=direction, identity="shared",
                                                  read=True, activate=enabled, changed=changed))
                    expected = json.loads(json.dumps(self.initial))
                    if enabled:
                        grants = (expected["peer_permissions"]["shared"] if direction == "incoming"
                                  else expected["hosts"]["shared"]["permissions"])
                        grants.append("workspace.activate")
                    self.assertEqual(core.config(), expected)

    def test_show_never_writes(self):
        before = core._file().stat()
        self.cli("incoming", "show")
        self.cli("outgoing", "show")
        after = core._file().stat()
        self.assertEqual((before.st_ino, before.st_mtime_ns), (after.st_ino, after.st_mtime_ns))

    def test_revoke_even_without_read(self):
        config = core.config()
        config["peer_permissions"]["shared"] = ["workspace.activate"]
        config["hosts"]["shared"]["permissions"] = ["workspace.activate"]
        core.save_config(config)
        for direction in ["incoming", "outgoing"]:
            result = self.cli(direction, "deny")
            self.assertTrue(result["changed"])
            self.assertFalse(result["read"])
            self.assertFalse(result["activate"])
            self.cli(direction, "allow", error="DENIED")
            self.assertFalse(self.cli(direction, "show")["activate"])

    def test_unknown_identity_and_simulation(self):
        for direction in ["incoming", "outgoing"]:
            for action in ["show", "allow", "deny"]:
                self.cli(direction, action, identity="unknown", error="HOST_NOT_CONFIGURED")
                with patch.dict(os.environ, DD_SIMULATE="1"):
                    self.cli(direction, action, error="DENIED")
        self.assertEqual(core.config(), self.initial)

    def test_concurrent_updates(self):
        pairs = [(direction, peer) for direction in ["incoming", "outgoing"]
                 for peer in ["shared", "other"]]
        with ThreadPoolExecutor(max_workers=8) as pool:
            tasks = [pool.submit(core.workspace_access, direction, peer, "allow")
                     for direction, peer in pairs * 2]
            self.assertEqual(sum(task.result()["changed"] for task in tasks), len(pairs))
        for direction, peer in pairs:
            self.assertTrue(core.workspace_access(direction, peer, "show")["activate"])
