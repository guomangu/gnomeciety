import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recette import cli


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DD_SIMULATE="0"))
        self.tty = self.enterContext(patch.object(cli.sys.stdin, "isatty", return_value=True))
        self.hosts = self.enterContext(patch.object(cli.core, "hosts", return_value={"acer": {"wan_enabled": False}}))
        self.peer = self.enterContext(patch.object(cli.readiness, "inspect"))
        self.peer.return_value = dict(ready=True, simulation=False, mode="lan", peer="responded",
                                      peer_version=cli.__version__, effective=["workspaces.list", "workspace.activate"])
        self.rpc = self.enterContext(patch.object(cli, "invoke"))

    def test_noninteractive(self):
        self.tty.return_value = False
        self.assertFalse(cli.attempt(2, lambda *_: None))
        self.peer.assert_not_called()

    def test_simulation(self):
        os.environ["DD_SIMULATE"] = "1"
        self.assertFalse(cli.attempt(2, lambda *_: None))
        self.peer.assert_not_called()

    def test_compatible_peer_report(self):
        for version in ("0.5.2", "0.5.3", "0.5.4", "0.6.0", "0.6.1", "0.7.0", "0.7.1", "0.7.2", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.11.1", "0.12.0", "0.12.1", "0.12.2", "0.12.3", "0.12.4", "0.12.5", cli.__version__):
            self.peer.return_value["peer_version"] = version
            stages = {}
            with patch.object(cli.roundtrip, "run", return_value=True) as run:
                self.assertTrue(cli.attempt(2, stages.__setitem__))
                run.assert_called_once()
            self.assertEqual(stages["preflight"], dict(state="READY", ready=True, peer_version=version))

    def test_waypipe_optional(self):
        self.peer.return_value.update(ready=False, control_ready=True, missing=["app.prepare"])
        with patch.object(cli.roundtrip, "run", return_value=True):
            self.assertTrue(cli.attempt(2, lambda *_: None))

    def test_wrong_peer(self):
        for key, value in (("effective", []), ("peer_version", "0.4.0"), ("simulation", True)):
            with patch.dict(self.peer.return_value, {key: value}):
                self.assertFalse(cli.attempt(2, lambda *_: None))
        self.rpc.assert_not_called()

    def test_route(self):
        self.rpc.return_value = (1, [("acer", "", "", ["route:wan", "workspace.activate", "workspaces.list"])])
        self.assertFalse(cli.attempt(2, lambda *_: None))
        self.assertEqual(self.rpc.call_count, 1)

    def test_interrupt(self):
        from contextlib import chdir
        def interrupt(invoke, host, number, ask, record):
            record("outward", dict(state="VERIFIED", ready=True))
            raise KeyboardInterrupt
        with tempfile.TemporaryDirectory() as root, chdir(root), patch.object(cli.roundtrip, "run", interrupt):
            self.assertEqual(cli.main([]), 1)
            path, = Path("build").glob("*.json")
            report = json.loads(path.read_text())
            self.assertFalse(report["ready"])
            self.assertEqual(report["stages"]["stop"]["state"], "INTERRUPTED")
            self.assertEqual(report["stages"]["outward"]["state"], "VERIFIED")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
