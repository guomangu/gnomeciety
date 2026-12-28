"""Measure aggregate local Ethernet traffic without generating network traffic."""
from pathlib import Path
import re
import time

from . import core

SYS_NET = Path("/sys/class/net")


def _read(path):
    return path.read_text(encoding="ascii").strip()


def _snapshot(path):
    if not (path / "device").exists() or _read(path / "type") != "1" or (path / "wireless").exists():
        raise ValueError("INVALID_INTERFACE")
    if _read(path / "operstate") != "up" or _read(path / "carrier") != "1":
        raise ValueError("LINK_DOWN")
    index = int(_read(path / "ifindex"))
    rx = int(_read(path / "statistics/rx_bytes"))
    tx = int(_read(path / "statistics/tx_bytes"))
    if index <= 0 or min(rx, tx) < 0:
        raise ValueError("STATS_UNAVAILABLE")
    try:
        speed = int(_read(path / "speed"))
    except (ValueError, OSError):
        speed = 0
    return index, rx, tx, speed if 0 < speed < 4294967295 else None


def sample(host, seconds=2):
    if type(seconds) not in (float, int) or not 0.1 <= seconds <= 30:
        return dict(ok=False, error="INVALID_DURATION")
    try:
        try:
            profile = core.hosts().get(host)
        except ValueError:
            return dict(ok=False, error="INVALID_INTERFACE")
        if profile is None:
            return dict(ok=False, error="UNKNOWN_HOST")
        if profile.get("simulated"):
            return dict(ok=False, error="INVALID_INTERFACE")
        name = profile.get("interface")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", name):
            return dict(ok=False, error="INVALID_INTERFACE")
        path = SYS_NET / name
        index, rx, tx, speed = _snapshot(path)
        start = time.monotonic()
        time.sleep(seconds)
        current, received, sent, current_speed = _snapshot(path)
        elapsed = time.monotonic() - start
        if index != current or speed != current_speed:
            return dict(ok=False, error="LINK_CHANGED")
        if received < rx or sent < tx:
            return dict(ok=False, error="COUNTER_RESET")
        if elapsed <= 0:
            return dict(ok=False, error="STATS_UNAVAILABLE")
        factor = 8 / (elapsed * 1_000_000)
        down, up = (received - rx) * factor, (sent - tx) * factor
        return dict(ok=True, seconds=elapsed, rx_mbps=down, tx_mbps=up,
                    speed_mbps=speed, peak_percent=max(down, up) * 100 / speed if speed else None)
    except (OSError, TypeError, ValueError, OverflowError) as exc:
        code = str(exc)
        if code not in ("INVALID_INTERFACE", "LINK_DOWN", "LINK_CHANGED"):
            code = "STATS_UNAVAILABLE"
        return dict(ok=False, error=code)
