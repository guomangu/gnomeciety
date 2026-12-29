"""One local Wayland output for a single game launch, never a remote option."""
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

_SOCKET = "DD_GAME_SOCKET"
_LANGUAGE = "DD_GAME_ORIGINAL_LANGUAGE"
_LIMIT = 65536


def available():
    return bool(os.getenv("WAYLAND_DISPLAY") and os.getenv("XDG_RUNTIME_DIR") and
                all(shutil.which(tool) for tool in
                    ("dbus-run-session", "kwin_wayland", "waypipe", "xwayland-satellite")))


def command(args, env):
    """KWin parses its session argument. Only the fixed helper goes there."""
    if args[:3] != ["waypipe", "--xwls", "ssh"]:
        raise ValueError("GAME_XWAYLAND_MISSING")
    if not available() or not env.get("WAYLAND_DISPLAY"):
        raise ValueError("BACKEND_MISSING")
    name = "dd-game-" + secrets.token_hex(16)
    env[_SOCKET] = name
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
    return ["dbus-run-session", "--", "kwin_wayland",
            "--wayland-display", env["WAYLAND_DISPLAY"], "--socket", name,
            "--width", "1920", "--height", "1080", "--scale", "1",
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


def deliver(server, leader, args):
    data = json.dumps(args).encode("ascii")
    if len(data) > _LIMIT:
        raise ValueError("WAYPIPE_START_FAILED")
    conn, _ = server.accept()
    with conn:
        conn.settimeout(2)
        pid, uid, _ = struct.unpack("iII", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != os.getuid() or os.getsid(pid) != leader or os.getpgid(pid) != leader:
            raise ValueError("WAYPIPE_START_FAILED")
        if conn.send(data) != len(data):
            raise ValueError("WAYPIPE_START_FAILED")


def _session():
    name = os.environ.pop(_SOCKET, "")
    if (not re.fullmatch(r"dd-game-[0-9a-f]{32}", name) or
            os.getenv("WAYLAND_DISPLAY") != name or "WAYLAND_SOCKET" in os.environ):
        return 1
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
        conn.settimeout(3)
        conn.connect("\0" + name)
        args = json.loads(conn.recv(_LIMIT))
    if (not isinstance(args, list) or args[:3] != ["waypipe", "--xwls", "ssh"] or
            not all(isinstance(arg, str) for arg in args)):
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
