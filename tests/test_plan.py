"""Exercise the native SSH policy over its binary stdin/stdout interface."""
from pathlib import Path
import subprocess
import unittest


BINARY = Path(__file__).resolve().parents[1] / "target/release/dd-preflight"


def encode(**changes):
    fields = dict(mode="control", address="192.168.250.2", interface="eth0",
                  user="demo", network="lan", control_key="/keys/control",
                  waypipe_key="/keys/waypipe", operation="catalog.list",
                  permissions="catalog.list,app.prepare")
    fields.update(changes)
    return b"\0".join(field.encode("utf-8") for field in fields.values()) + b"\0"


@unittest.skipUnless(BINARY.is_file(), "Compiler dd-preflight avec make native")
class SSHPlanTests(unittest.TestCase):
    @staticmethod
    def invoke(data):
        return subprocess.run([BINARY, "ssh-plan"], input=data,
                              capture_output=True, timeout=3, check=False)

    def plan(self, **changes):
        response = self.invoke(encode(**changes))
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(response.stderr, b"")
        self.assertTrue(response.stdout.endswith(b"\0"))
        args = response.stdout[:-1].decode("utf-8").split("\0")
        self.assertNotIn("", args)
        self.assertNotIn("ssh", args)
        self.assertEqual(args[-1], "demo@" + changes.get("address", "192.168.250.2"))
        return args

    def reject(self, data, expected=None):
        response = self.invoke(data)
        self.assertNotEqual(response.returncode, 0)
        self.assertEqual(response.stdout, b"")
        codes = (expected,) if expected else (b"DENIED", b"ROUTE_MISMATCH")
        self.assertIn(response.stderr.strip(), codes)

    def test_identity_and_options(self):
        for mode, key, other in [("control", "/keys/control", "/keys/waypipe"),
                                 ("waypipe", "/keys/waypipe", "/keys/control")]:
            with self.subTest(mode=mode):
                args = self.plan(mode=mode, operation="app.prepare")
                self.assertEqual(args[args.index("-i") + 1], key)
                self.assertNotIn(other, args)
                self.assertEqual(args[args.index("-B") + 1], "eth0")
                for flag in ["-a", "-T", "-oBatchMode=yes", "-oIdentitiesOnly=yes",
                             "-oStrictHostKeyChecking=yes", "-oUpdateHostKeys=no"]:
                    self.assertIn(flag, args)

    def test_key_policy(self):
        key = "/keys/clé de contrôle"
        args = self.plan(control_key=key)
        self.assertEqual(args[args.index("-i") + 1], key)
        self.plan(waypipe_key="")
        for changes in [dict(control_key=""), dict(control_key="relative"),
                        dict(operation="app.prepare", waypipe_key=""),
                        dict(mode="waypipe", operation="app.prepare", waypipe_key="/keys/control")]:
            with self.subTest(changes=changes):
                self.reject(encode(**changes), b"DENIED")

    def test_permissions(self):
        for operation in ["hello", "status"]:
            self.plan(operation=operation, permissions="")
        for grants in ["", "app.prepare", "catalog.list.extra"]:
            with self.subTest(grants=grants):
                self.reject(encode(permissions=grants), b"DENIED")

    def test_display_requires_workspace_and_direct_control(self):
        fields = dict(operation="display.connect", permissions="workspaces.list")
        self.plan(**fields)
        for changes in [dict(mode="waypipe"), dict(network="wan"), dict(permissions="catalog.list")]:
            self.reject(encode(**(fields | changes)), b"DENIED")

    def test_invitations_need_authorized_lan_control(self):
        self.plan(operation="pair.request", permissions="workspaces.list")
        for changes in [dict(mode="waypipe"), dict(network="wan"), dict(permissions="app.prepare")]:
            self.reject(encode(operation="pair.request", **changes), b"DENIED")

    def test_private_networks(self):
        for address in ["10.1.2.3", "172.31.0.1", "192.168.250.2"]:
            self.plan(address=address)
        for address in ["100.64.0.1", "100.127.255.254"]:
            self.reject(encode(address=address), b"ROUTE_MISMATCH")
            self.plan(address=address, network="wan")
        for address in ["100.63.255.254", "100.128.0.1", "172.32.0.1", "203.0.113.42"]:
            with self.subTest(address=address):
                self.reject(encode(address=address, network="wan"), b"ROUTE_MISMATCH")

    def test_invalid_frames(self):
        for data in [b"", encode()[:-1], encode() + b"extra\0", b"\xff" + encode(),
                     encode(mode="unknown"), encode(user="-bad"), encode(interface="eth\x000")]:
            with self.subTest(data=data):
                self.reject(data)

    def test_openssh_effective_options(self):
        # -G resolves options locally and exits before connecting.
        args = self.plan(control_key="/dev/null")
        result = subprocess.run(["ssh", "-G", *args], check=True, text=True,
                                capture_output=True, timeout=3)
        options = dict(line.split(" ", 1) for line in result.stdout.splitlines() if " " in line)
        for name in ("batchmode", "identitiesonly", "stricthostkeychecking"):
            self.assertIn(options[name], ("yes", "true"))
        for name in ("forwardagent", "updatehostkeys"):
            self.assertIn(options[name], ("no", "false"))
        self.assertEqual(options["bindinterface"], "eth0")
        self.assertEqual(options["hostname"], "192.168.250.2")
