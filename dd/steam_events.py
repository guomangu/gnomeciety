"""Recent tracking events, never command lines, process IDs or log excerpts."""
import datetime
import os
from pathlib import Path
import re
import stat
import tempfile
import time

from . import core


_EVENT = re.compile(rb"^\[([0-9 :-]{19})\]\s+AppID ([0-9]+) (adding|no longer tracking) PID [0-9]+\b")


def _marker():
    name = "demo-49520" if os.getenv("DD_SIMULATE") == "1" else "launch-49520"
    return core.state_root() / name


def mark_launch():
    """Record the remote clock just before launch in the ticket directory."""
    path = _marker()
    try:
        info = path.parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            try:
                os.replace(tmp.name, path)
            except OSError:
                os.unlink(tmp.name)
    except OSError:
        # A diagnostic must never prevent launch after ticket redemption.
        pass


def launch_time():
    try:
        info = _marker().lstat()
    except OSError:
        return None
    if stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid():
        # Steam logs have one-second precision.
        return int(info.st_mtime)
    return None


def recent_events(home=None, now=None, since=None):
    root = Path.home() if home is None else home
    now = time.time() if now is None else now
    result = {}
    for base in (".local/share/Steam", ".steam/steam", ".steam/root"):
        path = root / base / "logs/gameprocess_log.txt"
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                    continue
                stream.seek(max(0, info.st_size - 131072))
                lines = stream.read(131072).splitlines()
        except OSError:
            continue
        for line in lines:
            match = _EVENT.match(line)
            if not match:
                continue
            try:
                stamp = datetime.datetime.fromisoformat(match[1].decode()).timestamp()
            except (OSError, OverflowError, ValueError):
                continue
            if not result:
                result = {"game-recent-add": False, "game-recent-exit": False}
            if match[2] != b"49520" or not 0 <= now - stamp <= 300 or (since is not None and stamp < since):
                continue
            result["game-recent-add" if match[3] == b"adding" else "game-recent-exit"] = True
        if result:
            break
    return result


def cloud_prompt(home=None, now=None, since=None):
    """Only expose the last recent Steam action for 49520 as a boolean."""
    root = Path.home() if home is None else home
    now = time.time() if now is None else now
    for base in (".local/share/Steam", ".steam/steam", ".steam/root"):
        path = root / base / "logs/console_log.txt"
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                    continue
                stream.seek(max(0, info.st_size - 131072))
                lines = stream.read(131072).splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if not re.match(rb"^\[[0-9 :-]{19}\] GameAction \[AppID 49520, ActionID [0-9]+\] :", line):
                continue
            try:
                stamp = datetime.datetime.fromisoformat(line[1:20].decode()).timestamp()
            except (OSError, OverflowError, ValueError):
                continue
            if 0 <= now - stamp <= 300 and (since is None or stamp >= since):
                return {"game-cloud-prompt": b"waiting for user response to SynchronizingCloud" in line}
            break
    return {}
