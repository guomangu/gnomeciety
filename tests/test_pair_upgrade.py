"""Exercise migration from the shipped read-only helper without SSH."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.getuid() == 0, "Pairing requires a non-root user")
class UpgradeTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.home = Path(tmp)
        self.server = self.home / "server"
        self.client = self.home / "client"
        for path in (self.client, self.server):
            path.mkdir(mode=0o700)
        self.lib = self.home / "libexec/distributed-desktops"
        self.lib.mkdir(parents=True)
        shutil.copytree(ROOT / "dd", self.lib / "dd", ignore=shutil.ignore_patterns("__pycache__"))
        for file in [ROOT / "distributed-desktops", ROOT / "packaging/distributed-desktops-pair"]:
            shutil.copy2(file, self.lib / file.name)

    def command(self, home, name, *args, data="", ok=True, extra=None):
        result = subprocess.run([self.lib / name, *args], input=data, text=True, timeout=8,
                                capture_output=True, env={"HOME": str(home), "PATH": "/usr/bin",
                                "XDG_CONFIG_HOME": str(home / ".config"), "LANG": "C.UTF-8", **(extra or {})})
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertNotIn("PRIVATE KEY", result.stdout + result.stderr)
        return result.stdout

    def pair(self, home, action, ok=True, **payload):
        result = self.command(home, "distributed-desktops", "pair", action,
                              data=json.dumps(payload), ok=ok)
        return json.loads(result) if ok else None

    def test_preserve_existing_pair(self):
        source = "192.168.250.1"
        key = self.client / "existing"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key],
                       check=True, env={"HOME": str(self.client)}, timeout=5)
        original = key.read_bytes()
        old = "distributed-desktops-pair"
        self.command(self.client, old, "client", "--id", "acer", "--user", "guest",
                     "--address", "192.168.250.2", "--interface", "eth0", "--name", "Acer",
                     "--key", key)
        invite = self.pair(self.client, "invite", host="acer", source=source, waypipe=True)
        self.assertTrue(original == key.read_bytes())
        self.assertNotIn(str(self.client), invite["invitation"])
        self.command(self.server, old, "host", "--id", "dell", "--source", source,
                     "--public-key", str(key) + ".pub", data=invite["control_fingerprint"] + "\n")
        auth = self.server / ".ssh/authorized_keys"
        with auth.open("a") as stream:
            stream.write("# unmanaged\n")
        before = auth.read_text()
        authorization = dict(peer="dell", source=source, permissions=[
            "catalog.list", "workspaces.list", "app.prepare"],
            invitation=invite["invitation"], control_fingerprint=invite["control_fingerprint"],
            waypipe_fingerprint=invite["waypipe_fingerprint"])
        for wrong in [dict(source="192.168.250.8"), dict(control_fingerprint="wrong"),
                      dict(waypipe_fingerprint="wrong")]:
            self.pair(self.server, "accept", ok=False, allow_shell=True,
                      **dict(authorization, **wrong))
        self.pair(self.server, "accept", ok=False, allow_shell=False, **authorization)
        self.assertEqual(auth.read_text(), before)
        # Run the real peer and invitation inbox in separate processes.
        request = dict(v=1, op="pair.request", id="probe", invitation=invite["invitation"])
        result = self.command(self.server, "distributed-desktops", "peer", "--stdio",
                              data=json.dumps(request) + "\n", extra=dict(
                                  DD_PEER_ID="dell", SSH_CONNECTION=source + " 3456 192.168.250.2 22"))
        self.assertTrue(json.loads(result)["queued"])
        self.assertEqual(auth.read_text(), before)
        item, = self.pair(self.server, "list")["pending"]
        self.assertEqual(item["invitation"], invite["invitation"])
        self.pair(self.server, "accept", allow_shell=True, token=item["token"], **authorization)
        self.assertFalse(self.pair(self.server, "list")["pending"])
        after = auth.read_text()
        self.assertIn(before, after)
        self.assertEqual(after.count("DD_PEER_ID=dell"), 1)
        self.assertEqual(after.count("ssh-ed25519 "), 2)
        self.pair(self.server, "rights", peer="dell", permissions=["catalog.list"])
        self.assertEqual(auth.read_text(), before)
        self.pair(self.server, "revoke", peer="dell")
        self.assertEqual(auth.read_text(), "# unmanaged\n")


class ConsentTest(unittest.TestCase):
    def test_gjs_consent(self):
        source = (ROOT / "extension/pairing.js").read_text()
        body = "\n".join(line for line in source.splitlines() if not line.startswith("import "))
        test = """
if (validAlias('-dell') || validAlias('a'.repeat(49)) || !validAlias('dell-1'))
    throw new Error('Alias');
const identity = {addresses: [
    {interface: 'eth0', address: '192.168.250.1'},
    {interface: 'wifi', address: '10.0.0.1'},
]};
if (uniqueSource(identity, 'eth0') !== '192.168.250.1' ||
    uniqueSource(identity, 'missing') || uniqueSource(identity, '') ||
    uniqueSource({addresses: null}, 'eth0'))
    throw new Error('Source must belong to the selected interface');
identity.addresses.push({interface: 'eth0', address: '192.168.250.2'});
if (uniqueSource(identity, 'eth0'))
    throw new Error('Ambiguous source');
const info = {source: 'private', control_fingerprint: 'control', waypipe_fingerprint: 'apps'};
for (const [source, control, waypipe, consent, result] of [
    ['private', 'control', 'apps', true, true],
    ['private', 'control', 'apps', false, false],
    ['other', 'control', 'apps', true, false],
    ['private', 'wrong', 'apps', true, false],
    ['private', 'control', 'wrong', true, false],
]) {
    if (verifyInvitation(info, source, control, waypipe, consent) !== result)
        throw new Error('Invalid consent');
}
info.waypipe_fingerprint = null;
if (!verifyInvitation(info, 'private', 'control', null, false) ||
    verifyInvitation(info, 'private', 'control', null, true))
    throw new Error('Invalid read-only authorization');
"""
        with tempfile.TemporaryDirectory() as temp:
            module = Path(temp) / "confirm.js"
            module.write_text(body + test)
            subprocess.run(["gjs", "-m", module], timeout=5, check=True)
