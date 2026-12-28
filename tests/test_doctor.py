"""Hermetic tool probes. No session bus or network access required."""
import json
import os
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import patch

from dd import doctor


class DoctorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict(os.environ, PATH=directory.name, XDG_SESSION_TYPE="wayland")
        env.start()
        self.addCleanup(env.stop)
        self.sample = {
            "schema": 1, "bus": "blocked", "wayland": "absent",
            "netlink": "unknown", "render": "available",
            "tools": {"ip": "available", "ssh": "available", "waypipe": "absent"},
        }

    def script(self, name, body):
        path = self.root / name
        path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        path.chmod(0o700)
        return path

    def report(self, native=None):
        with patch.object(doctor, "preflight", return_value=native):
            return doctor.report()

    def test_missing_tools(self):
        report = self.report()
        self.assertIsNone(report["private_ipv4_count"])
        self.assertIsNone(report["preflight"])
        self.assertEqual(report["services"]["sunshine"], "unavailable")
        self.assertFalse(report["commands"]["ip"])

    def test_successful_empty_ip_vs_failed_ip(self):
        self.script("ip", "exit 0")
        self.assertEqual(self.report()["private_ipv4_count"], 0)
        self.script("ip", "echo 'inet 192.168.0.1/24'; exit 1")
        self.assertIsNone(self.report()["private_ipv4_count"])

    def test_redacted_report(self):
        self.script("ip", "echo '2: demo inet 192.168.0.1/24 scope global demo'")
        self.script("systemctl", """
case "$*" in
    "--user is-active sunshine") echo inactive; exit 3 ;;
    "--user is-active distributed-desktops") echo active; exit 0 ;;
    *) echo 'private session details' >&2; exit 1 ;;
esac""")
        report = self.report(self.sample)
        self.assertEqual(report["private_ipv4_count"], 1)
        self.assertEqual(report["preflight"], self.sample)
        self.assertEqual(report["services"]["sunshine"], "inactive")
        self.assertEqual(report["services"]["distributed-desktops"], "active")
        self.assertEqual(report["services"]["gnome-remote-desktop"], "unavailable")
        self.assertNotIn("192.168.0.1", json.dumps(report))
        self.assertNotIn("private session details", json.dumps(report))

    def test_preflight_contract(self):
        def probe(text, status=0):
            binary = self.script("native", f"echo {shlex.quote(text)}\nexit {status}")
            return doctor.preflight(binary)

        self.assertIsNone(doctor.preflight(self.root / "missing"))
        self.assertEqual(probe(json.dumps(self.sample)), self.sample)
        self.assertIsNone(probe(json.dumps(self.sample), 1))
        for payload in ("not JSON", "[]", "{}", json.dumps(dict(self.sample, schema=2)),
                        json.dumps(dict(self.sample, render="invalid")),
                        json.dumps(dict(self.sample, tools={"ssh": "available"}))):
            with self.subTest(payload=payload):
                self.assertIsNone(probe(payload))


class LinkTest(unittest.TestCase):
    def test_no_route_does_not_hide_carrier(self):
        with patch.object(doctor, "link", return_value={"carrier": True, "speed_mbps": 1000}), \
                patch.object(doctor, "probe", return_value=""):
            result = doctor.route("192.168.250.2", "eth0")
        self.assertTrue(result["unavailable"])
        self.assertEqual(result["link"]["speed_mbps"], 1000)
        self.assertNotIn("direct", result)

    def test_link_loss_and_invalid_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "eth0").mkdir()
            (root / "eth0/speed").write_text("1000")
            (root / "eth0/carrier").write_text("0")
            self.assertEqual(doctor.link("eth0", root), {"carrier": False, "speed_mbps": None})
            self.assertIsNone(doctor.link("unknown", root)["carrier"])
            with self.assertRaises(ValueError):
                doctor.link("../", root)
