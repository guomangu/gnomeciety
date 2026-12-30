"""One local Wayland output for a single Waypipe launch, never a remote option."""
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import socket
import struct
import sys

# Waypipe takes a target in bits per frame, not a link throughput cap.
# The session helper is run with python -I, so keep its allowlist standalone.
VIDEO_OPTIONS = {fps: f"--video=h264,bpf={60_000_000 // fps}" for fps in (60, 90, 120)}
APPLICATION = "app"
POINTER_APPLICATION = "app-pointer"
_SOCKET = "DD_GAME_SOCKET"
_LANGUAGE = "DD_GAME_ORIGINAL_LANGUAGE"
_LIMIT = 65536


def available(*, require_xwls=True):
    return bool(os.getenv("WAYLAND_DISPLAY") and os.getenv("XDG_RUNTIME_DIR") and
                all(shutil.which(tool) for tool in
                    ("dbus-run-session", "/usr/bin/kwin_wayland", "waypipe")) and
                (not require_xwls or shutil.which("xwayland-satellite")))


def _valid_prefix(args, application):
    return (len(args) >= 3 and args[0] == "waypipe" and args[1] in VIDEO_OPTIONS.values()
            and ((application and args[2] == "ssh") or args[2:4] == ["--xwls", "ssh"]))


def command(args, env, *, application=False, pointer=False):
    """KWin parses its session argument. Only the fixed helper goes there."""
    if not _valid_prefix(args, application):
        raise ValueError("GAME_XWAYLAND_MISSING")
    if not available(require_xwls=args[2] == "--xwls") or not env.get("WAYLAND_DISPLAY"):
        raise ValueError("BACKEND_MISSING")
    name = ("dd-app-" if application else "dd-game-") + secrets.token_hex(16)
    # The standalone session helper runs under python -I without package imports.
    from .game import disable_mangohud
    disable_mangohud(env)
    env[_SOCKET] = name
    env.pop("DD_POINTER_OWNER", None)
    # No third-party Qt search path in the dedicated compositor or its child.
    env.pop("QT_PLUGIN_PATH", None)
    plugins = Path(__file__).resolve().parents[1] / "private-qt"
    if (pointer or not application) and (plugins / "kwin/plugins/ddpointer.so").is_file():
        env["QT_PLUGIN_PATH"] = str(plugins)
        env["DD_POINTER_OWNER"] = str(os.getpid())
    # Keep the two KWin pointer-lock indications predictable for GNOME.
    # Do not propagate the language override to Waypipe.
    env.pop(_LANGUAGE, None)
    if "LANGUAGE" in env:
        env[_LANGUAGE] = env["LANGUAGE"]
    env["LC_ALL"] = "C"
    env["LANGUAGE"] = "C"
    # An inherited connection descriptor takes precedence over WAYLAND_DISPLAY.
    env.pop("WAYLAND_SOCKET", None)
    env.pop("DISPLAY", None)
    env.pop("SESSION_MANAGER", None)
    helper = shlex.join([sys.executable, "-I", str(Path(__file__).resolve())])
    # Let the parent compositor negotiate the fullscreen size and scale.
    return ["dbus-run-session", "--", "/usr/bin/kwin_wayland",
            "--wayland-display", env["WAYLAND_DISPLAY"], "--socket", name,
            "--output-count", "1", "--fullscreen", "true",
            "--no-global-shortcuts", "--no-kactivities", "--no-lockscreen",
            "--exit-with-session", helper]


def channel(env):
    """One anonymous Linux socket, with no ticket in KWin's environment or logs."""
    server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        server.settimeout(8)
        server.bind("\0" + env[_SOCKET])
        server.listen(1)
        return server
    except BaseException:
        server.close()
        raise


def deliver(server, leader, args, *, attest=None):
    data = json.dumps(args).encode("ascii")
    if len(data) > _LIMIT:
        raise ValueError("WAYPIPE_START_FAILED")
    conn, _ = server.accept()
    with conn:
        conn.settimeout(2)
        pid, uid, _ = struct.unpack("iII", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != os.getuid() or os.getsid(pid) != leader or os.getpgid(pid) != leader:
            raise ValueError("WAYPIPE_START_FAILED")
        if attest is not None:
            attest(pid)
        if conn.send(data) != len(data):
            raise ValueError("WAYPIPE_START_FAILED")


def _session():
    os.environ.pop("QT_PLUGIN_PATH", None)
    os.environ.pop("DD_POINTER_OWNER", None)
    name = os.environ.pop(_SOCKET, "")
    if (not re.fullmatch(r"dd-(?:game|app)-[0-9a-f]{32}", name) or
            os.getenv("WAYLAND_DISPLAY") != name or "WAYLAND_SOCKET" in os.environ):
        return 1
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
        conn.settimeout(3)
        conn.connect("\0" + name)
        args = json.loads(conn.recv(_LIMIT))
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        return 1
    if not _valid_prefix(args, name.startswith("dd-app-")):
        return 1
    os.environ.pop("LANGUAGE", None)
    if _LANGUAGE in os.environ:
        os.environ["LANGUAGE"] = os.environ.pop(_LANGUAGE)
    os.execvp("waypipe", args)


if __name__ == "__main__":
    try:
        sys.exit(_session())
    except (OSError, ValueError):
        sys.exit(1)
