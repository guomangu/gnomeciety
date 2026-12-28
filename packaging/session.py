"""Run the packaged daemon and CLI on an isolated broker with simulated hosts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def scenario():
    binary = Path("build/usr/bin/distributed-desktops").absolute()

    def cli(*args):
        return json.loads(subprocess.check_output([binary, *args], timeout=8))

    daemon = subprocess.Popen([binary, "daemon"])
    try:
        subprocess.run(["gdbus", "wait", "--session", "--timeout=5",
                        "org.example.DistributedDesktops1"], timeout=8, check=True)
        hosts = cli("hosts", "list")["hosts"]
        assert {row[0] for row in hosts} == {"acer", "dell"}
        assert all("route:simulation" in row[3] for row in hosts)
        assert cli("apps", "list", "acer", "--filter", "calc")["apps"]
        launch = cli("launch", "acer", "org.gnome.Calculator.desktop")["operation"]
        for _ in range(30):
            result = cli("status", launch)
            if result["state"] != "PENDING":
                break
            time.sleep(.05)
        assert result == {"state": "DONE", "detail": "SIMULATED"}, result
        before = cli("workspaces", "list", "acer")
        args = ["activate", "acer", before["session"], "w2", str(before["revision"]),
                "--request-id", "session-test"]
        op = cli(*args)["operation"]
        assert cli(*args)["operation"] == op
        for _ in range(30):
            status = cli("status", op)
            if status["state"] != "PENDING":
                break
            time.sleep(.05)
        assert status["state"] == "DONE", status
        after = cli("workspaces", "list", "acer")
        assert after["revision"] > before["revision"]
        assert [row[0] for row in after["workspaces"] if row[2]] == ["w2"]
        preview = cli("switch", "acer", "1")
        assert preview["state"] == "PREVIEW" and preview["previous"] == 2
        back = json.loads(subprocess.check_output(
            [binary, "switch", "acer", "1", "--apply"], input="oui\n", text=True, timeout=10))
        assert back["route"] == "simulation" and back["state"] == "VERIFIED" and back["active"] == 1
        print("Bus privé, CLI, catalogue, lancement et activation simulés vérifiés")
    finally:
        daemon.terminate()
        try:
            daemon.wait(timeout=3)
        except subprocess.TimeoutExpired:
            daemon.kill()
            daemon.wait()


if __name__ == "__main__":
    if sys.argv[1:] == ["--scenario"] and os.environ.get("DD_SIMULATE") == "1":
        scenario()
    else:
        with tempfile.TemporaryDirectory() as home:
            env = dict(HOME=home, PATH="/usr/bin:/bin", XDG_RUNTIME_DIR=home,
                       XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home, DD_SIMULATE="1")
            result = subprocess.run(["dbus-run-session", "--", sys.executable,
                                     __file__, "--scenario"], env=env)
            sys.exit(result.returncode)
