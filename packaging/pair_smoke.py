"""Two throwaway homes, ephemeral test key, no SSH server or connection."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def check():
    binary = Path("build/usr/bin/distributed-desktops-pair").absolute()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        client, host = root / "client", root / "host"
        for home in (client, host):
            (home / ".ssh").mkdir(parents=True, mode=0o700)
        key = client / ".ssh/dd-control"
        pub = Path(str(key) + ".pub")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
        fp = subprocess.check_output(["ssh-keygen", "-lf", pub], text=True).split()[1]
        initial = b"# Existing SSH settings"
        auth = host / ".ssh/authorized_keys"
        auth.write_bytes(initial)
        config = host / "distributed-desktops/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps(dict(schema=1, hosts={}, peer_permissions={"other": ["status"]})))

        def run(home, *args, answer="", ok=True):
            result = subprocess.run([binary, *args], env=dict(HOME=str(home), XDG_CONFIG_HOME=str(home),
                                     PATH="/usr/bin:/bin"), text=True, capture_output=True,
                                    input=answer + "\n", timeout=5)
            assert (result.returncode == 0) == ok, result.stderr
            return result.stdout

        outgoing = ["client", "--id", "acer", "--name", "Acer", "--address", "192.168.250.2",
                    "--user", "test", "--interface", "eth0", "--key", key]
        incoming = ["host", "--id", "dell", "--source", "192.168.250.1", "--public-key", pub]
        run(host, *incoming, answer="wrong", ok=False)
        run(host, *incoming, "--id", "bad id", answer=fp, ok=False)
        assert auth.read_bytes() == initial
        assert "dell" not in json.loads(config.read_text())["peer_permissions"]
        for _ in range(2):
            assert fp in run(client, *outgoing)
            run(host, *incoming, answer=fp)
        run(client, *outgoing, "--name", "changed", ok=False)
        profile = json.loads((client / "distributed-desktops/config.json").read_text())["hosts"]["acer"]
        assert profile["name"] == "Acer" and not profile["wan_enabled"]
        assert profile["permissions"] == ["catalog.list", "workspaces.list"]
        grants = json.loads(config.read_text())["peer_permissions"]
        assert grants == {"other": ["status"], "dell": profile["permissions"]}
        lines = auth.read_text().splitlines()
        assert len(lines) == 2 and lines[0].encode() == initial
        assert lines[1].startswith('from="192.168.250.1",restrict,command="DD_PEER_ID=dell ')
        assert ' peer --stdio" ssh-ed25519 ' in lines[1]
        run(host, *incoming, "--id", "another", answer=fp, ok=False)
        assert auth.read_text().splitlines() == lines
        print("Appairage local, empreinte, restrictions et préservation vérifiés")


if __name__ == "__main__":
    check()
