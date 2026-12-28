"""Recognize a local Steam launcher without accepting arguments from the peer."""
import os
import shutil
import subprocess
import time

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
        result = subprocess.run(["pgrep", "-r", "D,I,R,S,T,t,W", "-u", str(os.getuid()), "-x", "steam"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return {0: True, 1: False}.get(result.returncode)


def check_ready(restart=False):
    command()
    if not shutil.which("xwayland-satellite"):
        raise ValueError("GAME_XWAYLAND_MISSING")
    active = running()
    if active is None:
        raise ValueError("STEAM_CHECK_FAILED")
    if active and not restart:
        raise ValueError("APP_ALREADY_RUNNING")
    return active


def request_exit():
    active = running()
    if active is None:
        raise ValueError("STEAM_CHECK_FAILED")
    if not active:
        return
    try:
        helper = subprocess.Popen(["steam", "-shutdown"], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if helper.wait(timeout=6):
            raise ValueError("STEAM_EXIT_FAILED")
    except subprocess.TimeoutExpired:
        raise ValueError("STEAM_EXIT_TIMEOUT") from None
    except OSError:
        raise ValueError("STEAM_EXIT_FAILED") from None
    deadline = time.monotonic() + 7
    while time.monotonic() < deadline:
        active = running()
        if active is False:
            return
        if active is None:
            raise ValueError("STEAM_CHECK_FAILED")
        time.sleep(0.25)
    raise ValueError("STEAM_EXIT_TIMEOUT")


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
