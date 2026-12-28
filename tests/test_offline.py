"""Local integration of policy, SQLite, JSON peer and simulated desktop."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, core


class Offline(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=tmp.name,
                         XDG_CONFIG_HOME=tmp.name, DD_PEER_ID="controller",
                         DD_SIMULATE="0")
        env.start()
        self.addCleanup(env.stop)
        self.control = str(Path(tmp.name) / "control")
        self.waypipe = str(Path(tmp.name) / "waypipe")
        for path in (self.control, self.waypipe):
            Path(path).touch(mode=0o600)
        self.host = dict(name="Machine", address="192.168.250.2", interface="eth0",
                         user="demo", permissions=["app.prepare"], control_key=self.control,
                         waypipe_key=self.waypipe)
        self.config = dict(schema=1, hosts={"node": self.host},
                           peer_permissions={"controller": ["app.prepare"]})
        core.save_config(self.config)
        self.launch = dict(v=1, op="app.prepare", app="steam.desktop", profile="auto", id="r1")

    def test_config_rollback(self):
        for invalid in [dict(password="invalid"), dict(allow_fallback=True), dict(address="100.64.0.1"),
                        dict(address="203.0.113.1"), dict(waypipe_key=self.control)]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                core.save_config(dict(self.config, hosts={"node": dict(self.host, **invalid)}))
            self.assertEqual(core.config(), self.config)
        self.assertEqual(core._file().stat().st_mode & 0o777, 0o600)

    def test_only_one_ticket_consumer(self):
        ticket = core.prepare(self.launch)

        def consume_once(_):
            try:
                return core.consume(ticket)
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(consume_once, range(8)))
        self.assertCountEqual(results, [self.launch] + ["DENIED"] * 7)

    def test_ticket_expiry_and_revocation(self):
        with patch("dd.core.time.time", return_value=100):
            ticket = core.prepare(self.launch)
        with patch("dd.core.time.time", return_value=160), self.assertRaisesRegex(ValueError, "DENIED"):
            core.consume(ticket)
        ticket = core.prepare(self.launch)
        core.save_config(dict(self.config, peer_permissions={}))
        with self.assertRaisesRegex(ValueError, "DENIED"):
            core.consume(ticket)

    def test_no_replay_after_interruption(self):
        action = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            core.once("node", self.launch, action)
        with self.assertRaisesRegex(ValueError, "UNKNOWN_OUTCOME"):
            core.once("node", self.launch, action)
        action.assert_called_once_with()

    def test_peer_protocol(self):
        requests = [dict(self.launch, v=2), dict(self.launch, id="untrusted", app="wrong ; echo 'test'"),
                    dict(self.launch, op="catalog.list"), self.launch, self.launch,
                    dict(self.launch, profile="intel")]
        data = b'bad-json\n' + b''.join(backend._line(q) for q in requests)
        stdin = SimpleNamespace(buffer=BytesIO(data))
        stdout = SimpleNamespace(buffer=BytesIO())
        with patch("sys.stdin", stdin), patch("sys.stdout", stdout):
            self.assertEqual(backend.peer(), 0)
        results = list(map(json.loads, stdout.buffer.getvalue().splitlines()))
        self.assertEqual([r["ok"] for r in results], [False]*4 + [True]*2 + [False])
        self.assertEqual(results[4]["ticket"], results[5]["ticket"])
        with self.assertRaises(ValueError):
            backend._line({"data": "a" * (1 << 20)})

    def test_simulation_host_isolation(self):
        os.environ["DD_SIMULATE"] = "1"
        query = dict(v=1, op="workspaces.list", id="q")
        first = backend.call("acer", query)
        switch = dict(v=1, op="workspace.activate", session=first["session"],
                      workspace="w2", revision=first["revision"], id="switch")
        result = backend.call("acer", switch)
        self.assertEqual(result["active"], "w2")
        self.assertEqual(backend.call("acer", switch), result)
        with self.assertRaisesRegex(ValueError, "STALE_WORKSPACE"):
            backend.call("acer", dict(switch, id="obsolete"))
        self.assertEqual(backend.call("dell", query)["active"], "w1")
        core.revoke("acer")
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend.call("acer", query)
        self.assertEqual(set(core.hosts()), {"dell"})

    def test_capture_guard(self):
        os.environ["DD_SIMULATE"] = "1"
        req = dict(v=1, id="view", op="view.open", mode="moonlight")
        for source in ["", "remmina"]:
            with self.assertRaisesRegex(ValueError, "CAPTURE_LOOP"):
                backend.call("acer", dict(req, source=source))
        self.assertTrue(backend.close(backend.call("acer", dict(req, source="isolated"))["viewId"]))

    def test_route_mismatch(self):
        with patch("dd.backend.sp.run", return_value=SimpleNamespace(
                stdout=b'[{"dev":"wlan0"}]', returncode=0)), self.assertRaisesRegex(
                ValueError, "ROUTE_MISMATCH"):
            backend._route(self.host)

    def test_ssh_options(self):
        with patch("dd.backend._route"):
            with patch("dd.backend._planner", return_value=Path(os.environ["XDG_RUNTIME_DIR"]) / "missing"):
                with self.assertRaisesRegex(ValueError, "BACKEND_MISSING"):
                    backend._ssh(self.host)
            if not backend._planner().is_file():
                return
            for interactive, key in [(False, self.control), (True, self.waypipe)]:
                args = backend._ssh(self.host, interactive)
                self.assertIn("-oStrictHostKeyChecking=yes", args)
                self.assertIn("-a", args)
                self.assertIn(key, args)
                self.assertEqual(args[-1], "demo@192.168.250.2")

    @unittest.skipUnless(backend._planner().is_file(), "Compiler avec make native")
    def test_status_without_launch_privilege(self):
        self.host["permissions"] = ["catalog.list"]
        self.host.pop("waypipe_key")
        core.save_config(self.config)
        response = dict(ok=True, capabilities=["catalog.list"])
        with patch("dd.backend._route") as route, patch(
                "dd.backend._exchange", new=AsyncMock(return_value=response)) as exchange:
            request = dict(v=1, id="status", op="status")
            self.assertEqual(backend.call("node", request), response)
            self.assertIn(self.control, exchange.await_args.args[0])
            route.assert_called_once()
            with self.assertRaisesRegex(ValueError, "^PAIR_WAYPIPE_FIRST$"):
                backend.call("node", self.launch)
            exchange.assert_awaited_once()

    @unittest.skipUnless(backend._planner().is_file(), "Compiler avec make native")
    def test_direct_launch_rejects_missing_shared_or_public_identity(self):
        Path(self.waypipe).unlink()
        with self.assertRaisesRegex(ValueError, "WAYPIPE_KEY_MISSING"):
            backend._ssh(self.host)
        os.link(self.control, self.waypipe)
        with self.assertRaisesRegex(ValueError, "WAYPIPE_KEY_MISSING"):
            backend._ssh(self.host)
        Path(self.control).chmod(0o644)
        with self.assertRaisesRegex(ValueError, "CONTROL_KEY_MISSING"):
            backend._ssh(self.host, operation="status")

    def test_changed_host_key(self):
        proc = Mock(returncode=255, communicate=AsyncMock())
        proc.stdin.drain = AsyncMock()
        proc.stdout.readline = AsyncMock(return_value=b"")
        proc.stderr.read = AsyncMock(return_value=b"Host key verification failed")
        with patch("asyncio.create_subprocess_exec", return_value=proc), self.assertRaisesRegex(
                ValueError, "HOST_KEY_CHANGED"):
            asyncio.run(backend._exchange([], self.launch))
        proc.stdin.write.assert_called_once()
