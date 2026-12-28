"""Test private installs and upgrades without contacting the desktop."""
import json
import os
from pathlib import Path
import subprocess
import tempfile


with tempfile.TemporaryDirectory() as home:
    root = Path(home)
    env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=home, XDG_RUNTIME_DIR=home,
               DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent", DD_SIMULATE="1")
    def run(*args, **kwargs):
        return subprocess.check_output(args, env=env, text=True, timeout=15, **kwargs)

    profile = root / "remmina/test.remmina"
    profile.parent.mkdir()
    profile.write_text("sample")
    installer = ["python3", "packaging/user.py"]
    binary = root / ".local/bin/distributed-desktops"
    native = root / ".local/libexec/distributed-desktops/dd-preflight"
    run(*installer, "preview")
    assert not binary.exists()
    for _ in range(2):
        run(*installer, "install")
        assert native.is_file() and os.access(native, os.X_OK)
        report = json.loads(run(binary, "doctor", "--json"))
        assert report["schema"] == 1 and home not in json.dumps(report)
        assert report["installation"] == "user"
        assert run(binary, "--version").strip() == "distributed-desktops " + report["version"]
        assert report["preflight"]["schema"] == 1
        check = json.loads(run(binary, "check-host", "acer", "--connect"))
        assert check["ready"] and check["peer"] == "simulated"
        demo = json.loads(run(binary, "demo"))
        assert demo["before"] == "w1" and demo["after"] == "w2"
        hello = run(binary, "peer", "--stdio", input='{"v":1,"op":"hello","id":"test"}\n')
        assert json.loads(hello)["ok"] is True
    run(binary, "backup", root / "backup.json")
    assert (root / "backup.json").stat().st_mode & 0o777 == 0o600
    run(*installer, "uninstall")
    assert not native.exists() and not binary.is_symlink() and profile.read_text() == "sample"
    assert (root / "backup.json").exists()
    print("Installation, mise à niveau et désinstallation isolées validées")
