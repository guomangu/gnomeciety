"""Recent tracking events, never command lines, process IDs or log excerpts."""
import datetime
import os
from pathlib import Path
import re
import stat
import time


_EVENT = re.compile(rb"^\[([0-9 :-]{19})\]\s+AppID 49520 (adding|no longer tracking) PID [0-9]+\b")


def recent_events(home=None, now=None):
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
            if not 0 <= now - stamp <= 300:
                continue
            result["game-recent-add" if match[2] == b"adding" else "game-recent-exit"] = True
        if result:
            break
    return result
