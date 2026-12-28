"""Recognize a local Steam launcher without accepting arguments from the peer."""
import os
import shutil
import subprocess

from . import core

APP_ID = "49520"
URI = ("steam://rungameid/" + APP_ID, "steam://run/" + APP_ID)


def borderlands(argv):
    if not argv:
        return False
    program = argv[0]
    if program not in ("steam", "/usr/bin/steam", "xdg-open", "/usr/bin/xdg-open"):
        return False
    return ((len(argv) == 2 and argv[1] in URI) or
            (os.path.basename(program) == "steam" and argv[1:] == ["-applaunch", APP_ID]))


def command():
    if not shutil.which("steam"):
        raise ValueError("STEAM_MISSING")
    return ["steam", "-applaunch", APP_ID]


def running():
    try:
        result = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "steam"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return {0: True, 1: False}.get(result.returncode)


def check_ready():
    command()
    if not shutil.which("xwayland-satellite"):
        raise ValueError("GAME_XWAYLAND_MISSING")
    active = running()
    if active is None:
        raise ValueError("STEAM_CHECK_FAILED")
    if active:
        raise ValueError("APP_ALREADY_RUNNING")


def shortcut_present():
    from .catalog_launch import resolve
    for entry in core.catalog():
        if ("borderlands" in entry["name"].casefold() or APP_ID in entry["id"]):
            try:
                if borderlands(resolve(entry["id"])[0]):
                    return True
            except ValueError:
                continue
    return False
