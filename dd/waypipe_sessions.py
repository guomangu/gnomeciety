"""Process-local registry. Only the launcher may attach a new Waypipe session."""
from contextlib import contextmanager
import os
import signal
import subprocess
import threading
import time
import uuid


_lock = threading.Lock()
_slots = {}
_GRACE = 0.4


def _steam(app):
    return app.lower() in {"steam.desktop", "com.valvesoftware.steam.desktop",
                           "borderlands 2.desktop", "steam_app_49520.desktop"}


class _Slot:
    def __init__(self, host, app):
        self.host = host
        self.app = app
        self.id = uuid.uuid4().hex
        self.child = None
        self.deadline = None
        self.stop_requested = False

    def attach(self, child):
        with _lock:
            if self.child is not None or _slots.get(self.id) is not self:
                raise ValueError("DENIED")
            self.child = child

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
