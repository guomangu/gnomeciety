"""Private desired state for the single, session-bus Waypipe manager.

Only a confirmed, non-mirrored launch may create an intent. Never cache a
command, a ticket, SSH arguments, a restore token or any kind of input.
"""
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import threading
import time

from . import core, input_profiles, steam_launch

_LIMIT = 128
_TARGETS = ("current", "app-isolated", "app-isolated-pointer", "game-isolated")
_RETRY = frozenset({
    "HOST_OFFLINE", "SSH_REFUSED", "ROUTE_MISMATCH", "BUSY", "REMOTE_BUSY",
    "NOT_READY", "SESSION_LOCKED", "SESSION_BUS_UNAVAILABLE", "BRIDGE_UNAVAILABLE",
    "BRIDGE_ERROR", "REMOTE_BRIDGE", "DISPLAY_BUSY", "PEER_UPGRADE_REQUIRED",
})


def _allowed(host, app, profile, target):
    return (core._id(host) and core._label(app) and "/" not in app and app.endswith(".desktop")
            and profile in core.PROFILES and target in _TARGETS
            and (target != "game-isolated" or app.lower() in (a.lower() for a in steam_launch.GAME_APPS)))


def _binding(host):
    # Keep the same known_hosts policy as the input service, including hashed hosts.
    peer = core.hosts().get(host)
    if not peer or peer.get("simulated") or "app.prepare" not in peer["permissions"]:
        return None
    identity = [host, peer["address"], peer["interface"], peer["user"], peer.get("wan_enabled", False),
                peer["control_key"], peer["waypipe_key"], input_profiles.host_keys(peer["address"])]
    return hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()


def _leader(pid):
    """Process identity for Waypipe groups outliving the D-Bus service."""
    if type(pid) is not int or not 1 < pid <= 0x7fffffff:
        return ""
    try:
        fields = Path(f"/proc/{pid}/stat").read_bytes().rpartition(b") ")[2].split()
        if fields[0] in (b"Z", b"X"):
            return ""
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        return f"{boot}:{int(fields[19])}"
    except (OSError, ValueError, IndexError):
        return ""


def _database():
    if os.getenv("DD_SIMULATE") == "1":
        raise ValueError("DENIED")
    root = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "distributed-desktops-waypipe"
    if not root.is_absolute():
        raise ValueError("DENIED")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = root.lstat()
    if info.st_uid != os.getuid() or info.st_mode != stat.S_IFDIR | 0o700:
        raise ValueError("DENIED")
    path = root / "restore.sqlite"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise ValueError("DENIED")
    finally:
        os.close(fd)
    with closing(sqlite3.connect(path, timeout=0.1)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        version, = db.execute("PRAGMA user_version").fetchone()
        if version == 0:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE intents(
                host TEXT NOT NULL, app TEXT NOT NULL, profile TEXT NOT NULL,
                target TEXT NOT NULL, binding TEXT NOT NULL, pid INTEGER NOT NULL,
                stamp TEXT NOT NULL, blocked INTEGER NOT NULL CHECK(blocked IN (0,1)),
                PRIMARY KEY(host,app)) WITHOUT ROWID""")
            db.execute("PRAGMA user_version=1")
        elif version != 1:
            raise ValueError("INVALID_CONFIG")
        rows = db.execute("""SELECT host, app, profile, target, binding, pid, stamp, blocked
                             FROM intents ORDER BY host, app LIMIT ?""", (_LIMIT + 1,)).fetchall()
        if len(rows) > _LIMIT:
            raise ValueError("INVALID_CONFIG")
    return path, rows


@dataclass
class _Intent:
    profile: str
    target: str
    binding: str
    pid: int = 0
    stamp: str = ""
    blocked: bool = False
    starting: bool = False
    failures: int = 0
    due_at: float = 0


class Restore:
    """All scheduling is in memory. A restart retries only eligible intents."""
    def __init__(self):
        self._lock = threading.Lock()
        self._enabled = False
        self._active = set()
        self._items = {}
        self._path = None
        try:
            self._path, rows = _database()
            for host, app, profile, target, pin, pid, stamp, blocked in rows:
                if (_allowed(host, app, profile, target) and isinstance(pin, str)
                        and re.fullmatch("[a-f0-9]{64}", pin) and type(pid) is int
                        and isinstance(stamp, str) and blocked in (0, 1)):
                    self._items[host, app] = _Intent(profile, target, pin, pid, stamp, bool(blocked))
        except (OSError, sqlite3.Error, ValueError):
            # Storage failure must not break an interactive launch.
            self._path = None

    def _write(self, key, item=None):
        if self._path is None:
            return False
        try:
            with closing(sqlite3.connect(self._path, timeout=0.1)) as db, db:
                db.execute("PRAGMA trusted_schema=OFF")
                if item is None:
                    db.execute("DELETE FROM intents WHERE host=? AND app=?", key)
                else:
                    db.execute("""INSERT OR REPLACE INTO intents
                                  (host,app,profile,target,binding,pid,stamp,blocked)
                                  VALUES(?,?,?,?,?,?,?,?)""",
                               (*key, item.profile, item.target, item.binding,
                                item.pid, item.stamp, int(item.blocked)))
            return True
        except (OSError, sqlite3.Error):
            return False

    def remember(self, host, app, profile, target, pid=None):
        """Worker thread only. Bind an explicit launch to its verified peer."""
        if self._path is None or not _allowed(host, app, profile, target):
            return False
        try:
            pin = _binding(host)
        except (KeyError, OSError, ValueError, subprocess.TimeoutExpired):
            return False
        if not pin:
            return False
        key = (host, app)
        stamp = _leader(pid)
        item = _Intent(profile, target, pin, pid if stamp else 0, stamp)
        with self._lock:
            if key not in self._items and len(self._items) >= _LIMIT:
                return False
            if not self._write(key, item):
                return False
            self._items[key] = item
            self._active.add(key)
            return True

    def forget(self, host, app):
        key = (host, app)
        with self._lock:
            self._active.discard(key)
            item = self._items.get(key)
            if item is None:
                return False
            if not self._write(key):
                # Suppress replay in this service and keep the failed deletion visible.
                item.blocked = True
                return False
            del self._items[key]
            return True

    def due(self, enabled, active, limit=3):
        """Reserve at most one launch per peer per wave. Do not invoke SSH here."""
        now = time.monotonic()
        with self._lock:
            self._enabled = enabled is True
            self._active = set(active)
            for key, item in self._items.items():
                if item.stamp and item.stamp == _leader(item.pid):
                    self._active.add(key)
            busy = {host for (host, _), item in self._items.items() if item.starting}
            result = []
            if self._enabled:
                for key, item in sorted(self._items.items(), key=lambda pair: pair[1].due_at):
                    if len(busy) >= limit:
                        break
                    if (item.blocked or item.due_at > now or key in self._active or key[0] in busy):
                        continue
                    item.starting = True
                    busy.add(key[0])
                    result.append((*key, item.profile, item.target))
            return result

    def valid(self, host, app, profile=None, target=None):
        """Recheck an outstanding reservation outside the GLib thread."""
        key = (host, app)
        with self._lock:
            item = self._items.get(key)
            if (not self._enabled or not item or not item.starting or item.blocked
                    or (profile is not None and item.profile != profile)
                    or (target is not None and item.target != target)):
                return False
        try:
            pin = _binding(host)
        except (OSError, subprocess.TimeoutExpired):
            # A temporarily unavailable key reader never authorizes a launch.
            with self._lock:
                if self._items.get(key) is item and item.starting:
                    self._retry(item)
            return False
        except (KeyError, ValueError):
            pin = None
        with self._lock:
            if self._items.get(key) is not item or not self._enabled or not item.starting:
                return False
            if item.binding != pin:
                item.blocked = True
                self._write(key, item)
                return False
            return True

    def finish(self, host, app, error=None, pid=None):
        key = (host, app)
        with self._lock:
            item = self._items.get(key)
            if not item or not item.starting:
                return
            item.starting = False
            if item.blocked or error == "PAUSED":
                return
            if error in _RETRY:
                self._retry(item)
            elif error:
                item.blocked = True
                self._write(key, item)
            else:
                self._active.add(key)
                item.failures = 0
                item.due_at = 0
                item.stamp = _leader(pid)
                item.pid = pid if item.stamp else 0
                self._write(key, item)

    @staticmethod
    def _retry(item):
        item.failures = min(item.failures + 1, 6)
        item.due_at = time.monotonic() + min(60, 2 ** item.failures)

    def disconnected(self, host, app):
        with self._lock:
            key = (host, app)
            self._active.discard(key)
            item = self._items.get(key)
            if item:
                item.starting = False
                self._retry(item)

    def rows(self):
        with self._lock:
            return [(host, app,
                     "ACTIVE" if (host, app) in self._active else
                     "BLOCKED" if item.blocked else
                     "PAUSED" if not self._enabled else
                     "STARTING" if item.starting else
                     "RETRY" if item.failures else "PENDING")
                    for (host, app), item in sorted(self._items.items())]
