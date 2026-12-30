"""Process-local registry. Only the launcher may attach a new Waypipe session."""
from contextlib import contextmanager
from contextvars import ContextVar
import os
import signal
import subprocess
import sys
import threading
import time
import uuid

from .game_isolation import APPLICATION, POINTER_APPLICATION
from .steam_launch import GAME_APPS

_GAME_IDS = frozenset(app.lower() for app in GAME_APPS)
_STEAM_IDS = _GAME_IDS | {"steam.desktop", "com.valvesoftware.steam.desktop"}

_lock = threading.Lock()
_slots = {}
_GRACE = 0.4
_observer = ContextVar("waypipe_observer", default=None)


@contextmanager
def observing(observer):
    """Scope callbacks to a single launch, including its asyncio SSH exchange."""
    token = _observer.set(observer)
    try:
        yield
    finally:
        _observer.reset(token)


def restoring():
    observer = _observer.get()
    return observer is not None and observer.automatic


def active_apps():
    with _lock:
        return {(slot.host, slot.app) for slot in _slots.values()}



def _steam(app):
    return app.lower() in _STEAM_IDS


class _Slot:
    def __init__(self, host, app):
        self.host = host
        self.app = app
        self.id = uuid.uuid4().hex
        self.child = None
        self.isolated = False
        self.compositor = None
        self.deadline = None
        self.stop_requested = False
        self.observer = _observer.get()

    def attach(self, child, *, isolated=False):
        with _lock:
            if self.child is not None or _slots.get(self.id) is not self:
                raise ValueError("DENIED")
            self.child = child
            self.isolated = isolated

    def matches_isolation(self, *, game_only, pointer_only=False):
        # A game shortcut can also be launched as an ordinary app. The local
        # launcher mode, not the desktop ID alone, grants pointer eligibility.
        if self.isolated is True:
            return self.app.lower() in _GAME_IDS
        if game_only:
            return False
        return self.isolated == POINTER_APPLICATION or (not pointer_only and self.isolated == APPLICATION)

    def attest_helper(self, pid):
        """Bind the SO_PEERCRED peer's parent before the helper execs Waypipe."""
        with _lock:
            if (_slots.get(self.id) is not self or not self.starting or self.child is None
                    or not self.matches_isolation(game_only=False) or self.compositor is not None
                    or self.stop_requested or self.child.returncode is not None):
                return
            leader = self.child.pid
            try:
                if (os.getsid(pid) != leader or os.getpgid(pid) != leader
                        or not os.path.samefile(f"/proc/{pid}/exe", sys.executable)):
                    return
                parent = _parent_pid(pid)
                if not _compositor_child(parent, leader):
                    return
                stamp = _kwin_stamp(parent)
                try:
                    if not os.path.samefile(f"/proc/{parent}/exe", "/usr/bin/kwin_wayland"):
                        return
                except PermissionError:
                    # Fedora's KWin can acquire CAP_SYS_NICE on exec.
                    pass
                if _parent_pid(pid) == parent:
                    self.compositor = (parent, stamp)
            except (OSError, IndexError, ValueError):
                # An unavailable proof must not break the game launch.
                return

    def _signal(self, sig):
        # Called under _lock, before the only reap. Never target an inherited
        # group, a user-supplied PID or a process selected by window title.
        pid = self.child.pid
        try:
            if pid <= 1 or os.getpgid(pid) != pid or os.getsid(pid) != pid:
                return False
            os.killpg(pid, sig)
        except ProcessLookupError:
            return False
        return True

    def _poll(self, stop=False):
        child = self.child
        if _slots.get(self.id) is not self:
            return child.returncode
        try:
            # Leave the leader waitable until the whole group has been signalled.
            # Even if it exits before SSH, its PID cannot be recycled in between.
            if child.returncode is not None:
                _slots.pop(self.id)
                return child.returncode
            exited = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            _slots.pop(self.id)
            return child.poll()
        if self.deadline is None and (stop or exited):
            if self._signal(signal.SIGTERM):
                self.stop_requested = stop
                self.deadline = time.monotonic() + _GRACE
            elif not exited:
                raise ValueError("DENIED")
        if self.deadline is not None:
            if time.monotonic() < self.deadline:
                return None
            self._signal(signal.SIGKILL)
        if exited:
            result = child.poll()
            if result is not None:
                _slots.pop(self.id)
            return result
        return None

    def wait(self, timeout=None):
        end = time.monotonic() + timeout if timeout is not None else None
        while True:
            with _lock:
                result = self._poll()
            if result is not None:
                return result
            if end is None:
                time.sleep(0.1)
            else:
                remaining = end - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired("waypipe", timeout)
                time.sleep(min(0.05, remaining))


@contextmanager
def reserve(host, app, restart=False):
    slot = _Slot(host, app)
    slot.starting = True
    slot.restart = restart
    with _lock:
        if any(s.host == host and s.app == app and
               (restoring() or (s.starting and s.observer and s.observer.automatic))
               for s in _slots.values()):
            raise ValueError("BUSY")
        if _steam(app) and any(s.host == host and _steam(s.app) and (not restart or s.starting)
                               for s in _slots.values()):
            raise ValueError("APP_ALREADY_RUNNING")
        _slots[slot.id] = slot
    try:
        yield slot
    finally:
        with _lock:
            slot.starting = False
            if slot.child is None:
                _slots.pop(slot.id, None)


def list_sessions(host):
    with _lock:
        return [(s.id, s.app) for s in _slots.values() if s.host == host and s.child is not None]


def stop(host, session_id):
    with _lock:
        slot = _slots.get(session_id)
        if slot is None or slot.host != host or slot.child is None:
            return False
        slot._poll(stop=True)
    try:
        slot.wait(timeout=_GRACE + 1)
    except subprocess.TimeoutExpired:
        return False
    return True


def _parent_pid(pid):
    # The command name in /proc/<pid>/stat may contain spaces or parentheses.
    with open(f"/proc/{pid}/stat", "rb") as stream:
        return int(stream.read(4096).rpartition(b") ")[2].split()[1])


def _compositor_child(pid, leader):
    return (pid > 1 and pid != leader and os.getsid(pid) == leader and os.getpgid(pid) == leader
            and os.path.samefile(f"/proc/{leader}/exe", "/usr/bin/dbus-run-session")
            and _parent_pid(pid) == leader)


def _kwin_stamp(pid):
    # Linux stat fields 3 (state) and 22 (starttime) follow the final ') '.
    with open(f"/proc/{pid}/stat", "rb") as stream:
        fields = stream.read(4096).rpartition(b") ")[2].split()
    if fields[0] in (b"Z", b"X"):
        raise ProcessLookupError
    with open(f"/proc/{pid}/cmdline", "rb") as stream:
        if stream.read(128).partition(b"\0")[0] not in (b"kwin_wayland", b"/usr/bin/kwin_wayland"):
            raise ValueError("unexpected compositor")
    return int(fields[19])


def owns_isolated_game(pid):
    """Only the nested KWin process spawned by a live isolated game session."""
    return _owns_isolated(pid, game_only=True)


def owns_isolated_client(pid):
    """Confirm the local nested compositor for display adaptation only."""
    return _owns_isolated(pid, game_only=False)


def owns_isolated_pointer(pid):
    """Game or explicitly opted-in application. Never an existing-window mirror."""
    return _owns_isolated(pid, game_only=False, pointer_only=True)


def _owns_isolated(pid, *, game_only, pointer_only=False):
    if type(pid) is not int or not 1 < pid <= 0x7fffffff:
        return False
    with _lock:
        for slot in _slots.values():
            child = slot.child
            if (child is None or child.returncode is not None
                    or slot.stop_requested or slot.deadline is not None
                    or not slot.matches_isolation(game_only=game_only, pointer_only=pointer_only)):
                continue
            leader = child.pid
            try:
                # dbus-run-session is the unreaped group and session leader.
                # A sibling on the same private bus is not the compositor.
                if not _compositor_child(pid, leader):
                    continue
                try:
                    if os.path.samefile(f"/proc/{pid}/exe", "/usr/bin/kwin_wayland"):
                        return True
                except PermissionError:
                    # Never grant access on a name, inaccessible PID or stale PID alone.
                    if slot.compositor is not None and slot.compositor == (pid, _kwin_stamp(pid)):
                        return True
            except (OSError, IndexError, ValueError):
                continue
    return False


def owns_client(pid):
    """Match a local Wayland peer, never an X11-supplied remote PID or title."""
    if not 1 < pid <= 0x7fffffff:
        return False
    with _lock:
        if not _slots:
            return False
        try:
            leader = os.getsid(pid)
            return any(s.child is not None and s.child.pid == leader
                       and s.child.returncode is None and s.deadline is None
                       and os.path.samefile(f"/proc/{pid}/exe", f"/proc/{leader}/exe")
                       for s in _slots.values())
        except OSError:
            return False
