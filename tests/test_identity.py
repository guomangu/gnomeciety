"""Run the identity CLI with synthetic account, interface and public key data."""
from contextlib import redirect_stdout
from io import StringIO
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dd import cli, identity


IP = ("ip", "-j", "-4", "address", "show")
KEY = ("ssh-keygen", "-lf", "/etc/ssh/ssh_host_ed25519_key.pub", "-E", "sha256")
FINGERPRINT = "SHA256:" + "A" * 43


def interface(name, *addresses):
    return dict(ifname=name, addr_info=[
        dict(family="inet", local=ip, scope="global") for ip in addresses])


class DirectInterface(unittest.TestCase):
    def test_screen_addresses(self):
        hosts = {"acer": {"interface": "usb0", "address": "10.1.1.2", "user": "private"},
                 "wan": {"interface": "usb0", "wan_enabled": True},
                 "demo": {"interface": "usb0", "simulated": True}}
        local = {"interface": "usb0", "address": "10.1.1.1"}
        with patch("dd.identity._addresses", return_value=[local]) as probe:
            self.assertEqual(identity.screen_addresses(hosts),
                             {"destinations": [{"peer": "acer", "address": "10.1.1.1"}]})
            for ambiguous in (None, [], [local, dict(local, address="10.1.1.3")]):
                probe.return_value = ambiguous
                self.assertEqual(identity.screen_addresses(hosts), {"destinations": []})

    def test_direct_route_only(self):
        from dd.doctor import direct_interface
        with patch("dd.doctor.probe") as probe:
            for value in ("192.0.2.1", "127.0.0.1", "bad", "::1", "8.8.8.8"):
                self.assertIsNone(direct_interface(value))
            probe.assert_not_called()
            for rows in ([], [{"dev":"lo"}], [{"dev":"eth0", "gateway":"10.0.0.1"}],
                         [{"dev":"eth0"}, {"dev":"eth1"}], [{"dev":"eth0", "type":"local"}]):
                probe.return_value = json.dumps(rows)
                self.assertIsNone(direct_interface("10.0.0.2"))
            probe.return_value = '[{"dev":"eth0"}]'
            self.assertEqual(direct_interface("10.0.0.2"), "eth0")
            probe.assert_called_with("ip", "-j", "route", "get", "10.0.0.2")


class Identity(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(identity.socket, "gethostname", return_value="test-pc"))
        self.enterContext(patch.object(identity.os, "getuid", return_value=1234))
        self.account = self.enterContext(patch.object(
            identity.pwd, "getpwuid", return_value=SimpleNamespace(pw_name="demo")))
        self.outputs = {IP: "", KEY: ""}
        self.probe = self.enterContext(patch.object(
            identity.doctor, "probe", side_effect=lambda *args: self.outputs[args]))

    def report(self):
        with (patch.object(sys, "argv", ["distributed-desktops", "identity"]),
              redirect_stdout(StringIO()) as output):
            self.assertEqual(cli.main(), 0)
        self.assertNotIn("private-comment", output.getvalue())
        return json.loads(output.getvalue())

    def test_local_identity(self):
        self.outputs[IP] = json.dumps([
            interface("eth0", "192.168.250.1", "203.0.113.40"),
            interface("eth1", "10.2.3.4", "172.31.5.6"),
            interface("ignored", "127.0.0.1", "169.254.0.1", "100.64.0.1", "172.32.0.1")])
        self.outputs[KEY] = f"256 {FINGERPRINT} private-comment (ED25519)"
        result = self.report()
        addresses = result.pop("addresses")
        self.assertCountEqual(addresses, [
            {"interface": "eth0", "address": "192.168.250.1"},
            {"interface": "eth1", "address": "10.2.3.4"},
            {"interface": "eth1", "address": "172.31.5.6"}])
        self.assertEqual(result, dict(machine="test-pc", user="demo", fingerprint=FINGERPRINT))
        self.account.assert_called_once_with(1234)
        self.assertCountEqual([call.args for call in self.probe.call_args_list], [IP, KEY])

    def test_missing_probes(self):
        self.assertEqual(self.report(), dict(machine="test-pc", user="demo",
                                             addresses=None, fingerprint=None))

    def test_empty_addresses_and_malformed_key(self):
        self.outputs[IP] = "[]"
        self.outputs[KEY] = "256 SHA256:short private-comment (ED25519)"
        result = self.report()
        self.assertEqual(result["addresses"], [])
        self.assertIsNone(result["fingerprint"])

    def test_invalid_address_response(self):
        self.outputs[IP] = "private-comment"
        self.assertIsNone(self.report()["addresses"])
