"""Check both SSH identities explicitly. No ticket, window, or forwarding."""
import json
import os
import shutil
import subprocess

from . import backend, core, readiness


def tools():
    available = {name: bool(shutil.which(name)) for name in
            ("waypipe", "distributed-desktops", "dbus-run-session", "gnome-calculator",
             "steam", "xwayland-satellite")}
    from .game import video_available
    from . import steam_launch
    available["borderlands-shortcut"] = steam_launch.shortcut_present()
    from .steam_probe import probe
    from .steam_events import cloud_prompt, launch_time, recent_events
    available.update(probe())
    available.update(cloud_prompt(since=launch_time()))
    available.update(recent_events(since=launch_time()))
    game = available.get("game-executable")
    if game is None:
        game = steam_launch.game_running()
    if game is not None:
        available["borderlands-running"] = game
    active = steam_launch.running()
    if active is not None:
        available["steam-running"] = active
    available["mangohud"] = bool(shutil.which("mangohud"))
    available["video"] = video_available()
    available["catalog-launch"] = available["dbus-run-session"]
    return available


def inspect(name):
    report = dict(schema=1, ready=False, control=False, interactive=False, apps=[], catalog_launch=False)
    host = core.hosts().get(name)
    if not host or host.get("simulated") or "app.prepare" not in host["permissions"]:
        return dict(report, error="PAIR_WAYPIPE_FIRST")
    check = readiness.inspect(name, connect=True)
    report["control"] = check.get("control_ready", check["ready"])
    checks = check.get("checks", {})
    if "app.prepare" in check.get("missing", []):
        return dict(report, error="WAYPIPE_INVITATION_REQUIRED")
    if checks.get("control_key", "available") != "available":
        return dict(report, error="CONTROL_KEY_MISSING")
    if check.get("peer") == "failed":
        return dict(report, error=check["error"])
    if checks.get("waypipe_key", "available") != "available":
        return dict(report, error="WAYPIPE_KEY_MISSING")
    if not os.getenv("WAYLAND_DISPLAY") or not shutil.which("waypipe"):
        return dict(report, error="LOCAL_WAYPIPE_MISSING")
    if not check["ready"] or "app.prepare" not in check.get("effective", []):
        return dict(report, error=check.get("error", "DENIED"))
    try:
        if host != core.hosts().get(name):
            return dict(report, error="PROFILE_CHANGED")
        args = backend._ssh(host, interactive=True)
        result = subprocess.run(["ssh", *args, "distributed-desktops", "waypipe-tools"],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=12,
                                env=dict(os.environ, LC_ALL="C"))
        if result.returncode == 2:
            return dict(report, error="PEER_UPGRADE_REQUIRED")
        if result.returncode == 255:
            return dict(report, error=backend.ssh_error(result.stderr))
        if result.returncode or len(result.stdout) > 4096:
            return dict(report, error="WAYPIPE_SSH_FAILED")
        remote = json.loads(result.stdout)
        if not isinstance(remote, dict) or any(type(v) is not bool for v in remote.values()):
            raise ValueError("INVALID_MESSAGE")
    except ValueError as error:
        if str(error) in ("CONTROL_KEY_MISSING", "WAYPIPE_KEY_MISSING", "ROUTE_MISMATCH"):
            return dict(report, error=str(error))
        return dict(report, error="WAYPIPE_SSH_FAILED")
    except (OSError, subprocess.TimeoutExpired, RecursionError):
        return dict(report, error="WAYPIPE_SSH_FAILED")
    report["interactive"] = True
    report["game_shortcut"] = report["borderlands_shortcut"] = remote.get("borderlands-shortcut")
    report["game_running"] = report["borderlands_running"] = remote.get("borderlands-running")
    for key in ("game-cloud-prompt", "game-launcher", "game-session", "game-helper", "game-recent-add", "game-recent-exit"):
        report[key.replace("-", "_")] = remote.get(key)
    report["steam_running"] = remote.get("steam-running")
    report["remote_mangohud"] = remote.get("mangohud") is True
    report["remote_video"] = remote.get("video") is True
    if not remote.get("waypipe"):
        return dict(report, error="REMOTE_WAYPIPE_MISSING")
    if remote.get("gnome-calculator") and remote.get("dbus-run-session"):
        report["apps"].append("org.gnome.Calculator.desktop")
    if remote.get("steam") and remote.get("xwayland-satellite"):
        report["apps"].append("steam.desktop")
    report["catalog_launch"] = remote.get("catalog-launch", False) and remote.get("dbus-run-session", False)
    if not report["apps"] and not report["catalog_launch"]:
        return dict(report, error="NO_SUPPORTED_APP")
    return dict(report, ready=True)
