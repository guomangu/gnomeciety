"""Verify control-channel diagnostics independently of Waypipe and real SSH."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, readiness


class Reconnect(unittest.TestCase):
    def setUp(self):
        self.host = dict(address="192.168.250.2", interface="eth0", user="demo",
                         permissions=["catalog.list", "app.prepare"],
                         control_key="/fake/control", waypipe_key="/fake/waypipe")
        self.enterContext(patch.object(readiness.core, "hosts", return_value={"pc": self.host}))
        self.which = self.enterContext(patch.object(readiness.shutil, "which", return_value="/fake/bin"))
        self.known = self.enterContext(patch.object(readiness, "known_host", return_value="listed"))
        self.identity = self.enterContext(patch.object(backend, "identity", return_value="available"))
        self.enterContext(patch.object(readiness.os.path, "samefile", return_value=False))
        self.enterContext(patch.object(backend, "_ssh", return_value=[]))
        self.call = self.enterContext(patch.object(backend, "call", return_value={
            "ok": True, "version": "0.6.0", "capabilities": self.host["permissions"].copy()}))

    def partial_status(self):
        result = readiness.inspect("pc", connect=True)
        self.call.assert_called_once()
        self.assertEqual(self.call.call_args.args[1]["op"], "status")
        self.assertIs(result["control_ready"], True)
        self.assertIs(result["ready"], False)
        self.assertEqual(result["peer_version"], "0.6.0")
        self.assertIn("catalog.list", result["effective"])
        self.assertNotIn("/fake/", json.dumps(result))
        return result

    def test_missing_waypipe_binary(self):
        self.which.side_effect = lambda cmd: None if cmd == "waypipe" else "/fake/ssh"
        self.assertEqual(self.partial_status()["checks"]["waypipe"], "missing")

    def test_unavailable_waypipe_identity(self):
        self.identity.side_effect = lambda path: "available" if path == "/fake/control" else "missing"
        self.assertEqual(self.partial_status()["checks"]["waypipe_key"], "missing")

    def test_missing_launch_permission(self):
        self.call.return_value["capabilities"] = ["catalog.list"]
        self.assertEqual(self.partial_status()["missing"], ["app.prepare"])

    def test_known_host_required(self):
        self.known.return_value = "missing"
        result = readiness.inspect("pc", connect=True)
        self.call.assert_not_called()
        self.assertIs(result["control_ready"], False)
        self.assertFalse(result["ready"])

    def test_ready_when_complete(self):
        result = readiness.inspect("pc", connect=True)
        self.assertIs(result["control_ready"], True)
        self.assertIs(result["ready"], True)

    def test_transport_failures(self):
        for code in ["SSH_AUTH_DENIED", "SSH_REFUSED", "HOST_OFFLINE"]:
            with self.subTest(code=code):
                self.call.side_effect = ValueError(code)
                result = readiness.inspect("pc", connect=True)
                self.assertIs(result["control_ready"], False)
                self.assertFalse(result["ready"])
                self.assertEqual(result["error"], code)


class Exchange(unittest.TestCase):
    def test_ssh_errors_are_sanitized_and_not_retried(self):
        for stderr, code in [
            (b"demo@private: Permission denied (publickey).", "SSH_AUTH_DENIED"),
            (b"ssh: connect to host private port 22: Connection refused", "SSH_REFUSED"),
            (b"ssh: connect to host private port 22: No route to host", "HOST_OFFLINE"),
            (b"", "HOST_OFFLINE"),
        ]:
            with self.subTest(code=code):
                proc = Mock(returncode=255, communicate=AsyncMock())
                proc.stdin.drain = AsyncMock()
                proc.stdout.readline = AsyncMock(return_value=b"")
                proc.stderr.read = AsyncMock(return_value=stderr)
                with patch("asyncio.create_subprocess_exec", return_value=proc) as spawn:
                    with self.assertRaisesRegex(ValueError, "^" + code + "$"):
                        asyncio.run(backend._exchange([], {"v": 1, "id": "request", "op": "status"}))
                    spawn.assert_awaited_once()
                proc.stdin.write.assert_called_once()
                proc.communicate.assert_awaited_once()
