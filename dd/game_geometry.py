"""Private, session-scoped geometry monitor for the isolated Steam game."""
import ctypes as c
import os
from pathlib import Path
import re
import select
import stat
import time


def valid_displays(display, wayland):
    return bool(isinstance(display, str) and isinstance(wayland, str)
                and re.fullmatch(r":[0-9]{1,5}(?:\.0)?", display)
                and re.fullmatch(r"(?:wayland|waypipe)-[a-zA-Z0-9_-]{1,96}", wayland))


def game_process(pid, display, wayland, root=Path("/proc")):
    """Window properties are hints, never sufficient proof of a game session."""
    if type(pid) is not int or pid <= 1 or not valid_displays(display, wayland):
        return False
    path = root / str(pid)
    try:
        info = path.lstat()
        if info.st_uid != os.getuid() or not stat.S_ISDIR(info.st_mode):
            return False
        with (path / "comm").open("rb") as source:
            if source.read(64).rstrip(b"\n").lower() not in (b"borderlands2.ex", b"borderlands2.exe"):
                return False
        with (path / "environ").open("rb") as source:
            data = source.read(131073)
        if len(data) > 131072 or not data.endswith(b"\0"):
            return False
        fields = data.split(b"\0")
        for name in (b"DISPLAY=", b"WAYLAND_DISPLAY="):
            if sum(f.startswith(name) for f in fields) != 1:
                return False
        markers = [item for item in fields if item.startswith((b"SteamAppId=", b"SteamGameId="))]
        return (b"DISPLAY=" + display.encode() in fields
                and b"WAYLAND_DISPLAY=" + wayland.encode() in fields
                and bool(markers) and set(markers) <= {b"SteamAppId=49520", b"SteamGameId=49520"})
    except OSError:
        return False


def _size(value):
    return (isinstance(value, tuple) and len(value) == 2
            and all(type(n) is int and 0 < n <= 65535 for n in value))


class Guard:
    """Debounce both dimensions. Focus loss must not replenish the budget."""

    def __init__(self):
        self.sample = self.output = None
        self.count = self.attempts = 0
        self.next_allowed = 0
        self.matched = self.transition = None

    def observe(self, output, frame, now, *, child=None):
        # Retain proof only while the same aligned child stays at its old
        # full size. Parent and output notifications may arrive separately.
        if (not _size(output) or not isinstance(frame, tuple) or len(frame) != 4
                or not _size(frame[2:]) or not all(type(v) is int and v > 0 for v in frame[:2])):
            self.sample = self.matched = self.transition = None
            return None
        if self.matched and (self.matched != (frame[:2], child) or now - self.last_match > 5):
            self.matched = self.transition = None
        if self.matched:
            old = child[2:]
            for size in (output, frame[2:]):
                if size != old:
                    # A rotation can grow one axis while shrinking the other.
                    # Only a proven old fullscreen child can grow at all.
                    if (not any(a < b for a, b in zip(old, size))
                            or self.transition not in (None, size)):
                        self.matched = self.transition = None
                        break
                    self.transition = size
            if output == frame[2:] == old:
                self.transition = None
        if self.sample != (output, frame, child):
            self.sample = (output, frame, child)
            self.since = now
            self.count = 1
            return None
        self.count += 1
        if self.count < 3 or now - self.since < .5:
            return None
        if self.output != output:
            self.output = output
            self.attempts = 0
        size = frame[2:]
        if size == output and child:
            size = child[2:]
            if size == output:
                self.matched = (frame[:2], child)
                self.last_match = now
            elif any(a < b for a, b in zip(size, output)) and self.transition != output:
                return None
        target = output if self.transition == output and frame[2:] == output else tuple(map(min, output, size))
        if target == size:
            if size == output and now - self.since >= 10:
                self.attempts = 0
            return None
        if self.attempts >= 2 or now < self.next_allowed:
            return None
        self.attempts += 1
        self.next_allowed = now + 2
        return target


class X11:
    """Only inspect the active window on the private Xwayland display."""

    def __init__(self, display):
        self.lib = lib = c.CDLL("libX11.so.6")
        lib.XOpenDisplay.restype = c.c_void_p
        self.d = c.c_void_p(lib.XOpenDisplay(display.encode()))
        if not self.d:
            raise OSError("No X display")
        lib.XDefaultRootWindow.restype = c.c_ulong
        self.root = lib.XDefaultRootWindow(self.d)
        self.atoms = {name: lib.XInternAtom(self.d, name.encode(), False) for name in
                      ("_NET_ACTIVE_WINDOW", "_NET_WM_PID", "_NET_WM_STATE",
                       "_NET_WM_STATE_FULLSCREEN", "WM_CLASS")}

    def prop(self, window, name, kind):
        # XGetWindowProperty returns format-32 items in native C longs.
        actual, bits, length, remaining = c.c_ulong(), c.c_int(), c.c_ulong(), c.c_ulong()
        data = c.c_void_p()
        rc = self.lib.XGetWindowProperty(
            self.d, c.c_ulong(window), self.atoms[name], 0, 64, False, kind,
            c.byref(actual), c.byref(bits), c.byref(length), c.byref(remaining), c.byref(data))
        try:
            if rc or actual.value != kind or remaining.value or not data:
                return ()
            if kind == 31 and bits.value == 8:  # XA_STRING
                return c.string_at(data, length.value)
            if kind != 31 and bits.value == 32:
                return tuple(c.cast(data, c.POINTER(c.c_ulong))[:length.value])
            return ()
        finally:
            if data:
                self.lib.XFree(data)

    def frame(self, require_fullscreen=True):
        active = self.prop(self.root, "_NET_ACTIVE_WINDOW", 33)  # XA_WINDOW
        if len(active) != 1 or not active[0]:
            return None
        window = active[0]
        if self.prop(window, "WM_CLASS", 31) != b"steam_app_49520\0steam_app_49520\0":
            return None
        if require_fullscreen and self.atoms["_NET_WM_STATE_FULLSCREEN"] not in self.prop(window, "_NET_WM_STATE", 4):
            return None
        pid = self.prop(window, "_NET_WM_PID", 6)  # XA_CARDINAL
        if len(pid) != 1:
            return None
        geometry = self.child_geometry(window)
        if geometry:
            return window, pid[0], *geometry[2:]
        return None

    def child_geometry(self, window):
        root, x, y = c.c_ulong(), c.c_int(), c.c_int()
        width, height, border, depth = (c.c_uint() for _ in range(4))
        if self.lib.XGetGeometry(self.d, c.c_ulong(window), c.byref(root), c.byref(x), c.byref(y),
                                 c.byref(width), c.byref(height), c.byref(border), c.byref(depth)):
            if root.value == self.root and not border.value:
                return x.value, y.value, width.value, height.value
        return None

    def children(self, window):
        root, parent, count = c.c_ulong(), c.c_ulong(), c.c_uint()
        ids = c.POINTER(c.c_ulong)()
        try:
            ok = self.lib.XQueryTree(self.d, c.c_ulong(window), c.byref(root), c.byref(parent),
                                     c.byref(ids), c.byref(count))
            if ok and root.value == self.root and ids and count.value == 1 and ids[0] != self.root:
                return (ids[0],)
            return ()
        finally:
            if ids:
                self.lib.XFree(ids)

    def render_child(self, frame):
        # Proton can keep a stale render surface after its outer frame has
        # already adapted. Never infer a renderer from a partial or mixed tree.
        if not frame:
            return None
        children = self.children(frame[0])
        if len(children) != 1 or not children[0] or children[0] == frame[0]:
            return None
        geometry = self.child_geometry(children[0])
        if not geometry or geometry[:2] != (0, 0) or not _size(geometry[2:]):
            return None
        if self.prop(children[0], "_NET_WM_PID", 6) not in ((), (frame[1],)):
            return None
        return children[0], frame[1], *geometry[2:]

    def oversized_child(self, frame, output):
        if not frame or not _size(output) or frame[2:] != output:
            return None
        child = self.render_child(frame)
        if not child:
            return None
        width, height = child[2:]
        if width < output[0] or height < output[1] or (width, height) == output:
            return None
        return child

    def root_matches(self, size):
        return _size(size) and self.child_geometry(self.root) == (0, 0, *size)

    def shrink(self, frame, target, display, wayland, *, confirmed, child=None):
        window, pid, width, height = child or frame
        if (not _size(target) or target[0] > width or target[1] > height
                or target == (width, height) or not game_process(pid, display, wayland)
                or self.frame() != frame):
            return
        if child is not None:
            if self.oversized_child(frame, target) != child:
                return
        return self._resize(frame, child, target, display, wayland, confirmed)

    def _resize(self, frame, child, target, display, wayland, confirmed):
        if not confirmed():
            return
        window, pid = (child or frame)[:2]
        self.lib.XResizeWindow(self.d, c.c_ulong(window), *target)
        self.lib.XSync(self.d, False)
        if child is not None:
            # Observe once after the request. Never retry against a changed tree.
            return (self.frame() == frame and self.children(frame[0]) == (window,)
                    and game_process(pid, display, wayland)
                    and self.child_geometry(window) == (0, 0, *target))


def poll(guard, outputs, x11, display, wayland, now):
    size = outputs.size()
    # Xwayland may still expose a scaled desktop. An apparent oversized
    # fullscreen window can then be exactly right for its X11 root.
    def confirmed():
        if x11.root_matches(size) and outputs.size() == size:
            return True
        guard.observe(None, None, now)
        return False

    frame = x11.frame() if x11.root_matches(size) else None
    child = x11.render_child(frame) if frame and (frame[2:] == size or guard.matched) else None
    if child and not game_process(frame[1], display, wayland):
        frame = child = None
    target = guard.observe(size, frame, now, child=child)
    if not target:
        return
    if frame[2:] != size:
        x11.shrink(frame, target, display, wayland, confirmed=confirmed)
    elif child and guard.transition == target and guard.matched == (frame[:2], child):
        # Consume the proof even if final checks fail. No speculative retries.
        guard.matched = guard.transition = None
        if (game_process(frame[1], display, wayland) and x11.frame() == frame
                and x11.render_child(frame) == child):
            x11._resize(frame, child, target, display, wayland, confirmed)
    elif child:
        x11.shrink(frame, target, display, wayland, confirmed=confirmed, child=child)


class Outputs:
    """Track current physical wl_output v4 modes on one private connection."""

    def __init__(self, wayland):
        lib = self.lib = c.CDLL("libwayland-client.so.0")
        lib.wl_display_connect.restype = lib.wl_proxy_marshal_flags.restype = c.c_void_p
        self.d = c.c_void_p(lib.wl_display_connect(wayland.encode()))
        if not self.d:
            raise OSError("No Wayland display")
        self.fd = lib.wl_display_get_fd(self.d)
        self.outputs = {}
        self.pending = {}
        self.modes = {}
        self.listeners = []
        self.registry = self.create(self.d, 1, "wl_registry", 1, None)
        self.listen(self.registry, [(self.add, c.c_uint, c.c_char_p, c.c_uint),
                                    (self.remove, c.c_uint)])
        lib.wl_display_flush(self.d)

    def create(self, parent, opcode, name, version, *args):
        interface = c.byref(c.c_char.in_dll(self.lib, name + "_interface"))
        proxy = self.lib.wl_proxy_marshal_flags(parent, opcode, interface, version, 0, *args)
        if not proxy:
            raise OSError("No Wayland proxy")
        return c.c_void_p(proxy)

    def listen(self, proxy, handlers):
        # Wayland retains the listener table and the callbacks for the proxy lifetime.
        callbacks = [c.CFUNCTYPE(None, c.c_void_p, c.c_void_p, *args)(fn)
                     for fn, *args in handlers]
        table = (c.c_void_p * len(callbacks))(*(c.cast(f, c.c_void_p) for f in callbacks))
        self.listeners.append((table, callbacks))
        if self.lib.wl_proxy_add_listener(proxy, table, None):
            raise OSError("Cannot attach listener")

    def add(self, _, registry, name, interface, version):
        if interface != b"wl_output":
            return
        self.outputs[name] = None
        if version < 4 or len(self.listeners) >= 64:
            return
        proxy = self.create(self.registry, 0, "wl_output", 4, name, interface, 4, None)
        i, s = c.c_int, c.c_char_p

        def ignore(*_):
            pass

        self.listen(proxy, [(ignore, i, i, i, i, i, s, s, i),
                            (self.mode, c.c_uint, i, i, i), (self.done,),
                            (ignore, i), (ignore, s), (ignore, s)])
        self.outputs[name] = proxy.value

    def remove(self, _, registry, name):
        proxy = self.outputs.pop(name, None)
        if proxy:
            # wl_output.release, WL_MARSHAL_FLAG_DESTROY.
            self.lib.wl_proxy_marshal_flags(c.c_void_p(proxy), 0, None, 4, 1)
            self.pending.pop(proxy, None)
            self.modes.pop(proxy, None)

    def mode(self, _, proxy, flags, width, height, refresh):
        if flags & 1:  # WL_OUTPUT_MODE_CURRENT
            self.pending[proxy] = width, height

    def done(self, _, proxy):
        if proxy in self.pending:
            self.modes[proxy] = self.pending.pop(proxy)

    def size(self):
        if len(self.outputs) == 1 and not self.pending:
            return self.modes.get(next(iter(self.outputs.values())))
        return None


def main():
    display, wayland = os.getenv("DISPLAY"), os.getenv("WAYLAND_DISPLAY")
    if not valid_displays(display, wayland) or not stat.S_ISFIFO(os.fstat(0).st_mode):
        return
    outputs = Outputs(wayland)
    x11 = X11(display)
    guard = Guard()
    due = 0
    previous = None
    reported = False
    while True:
        # The launcher owns the sole writer. EOF terminates this helper.
        ready, _, _ = select.select([0, outputs.fd], [], [], max(0, due - time.monotonic()))
        if 0 in ready:
            return
        if outputs.fd in ready:
            if outputs.lib.wl_display_dispatch(outputs.d) < 0:
                return
            outputs.lib.wl_display_flush(outputs.d)
        now = time.monotonic()
        if now >= due:
            due = now + .3
            if not reported:
                size = outputs.size()
                if not _size(size) or not x11.root_matches(size):
                    previous = None
                elif previous == size:
                    # One small atomic write. A slow startup must not stop
                    # later monitoring if the launcher has already timed out.
                    try:
                        os.write(1, f"{size[0]}x{size[1]}\n".encode("ascii"))
                    except BrokenPipeError:
                        pass
                    reported = True
                else:
                    previous = size
            poll(guard, outputs, x11, display, wayland, now)


if __name__ == "__main__":
    try:
        main()
    except (OSError, AttributeError, ValueError):
        # Optional helper: never disrupt the launch if a display disappeared.
        pass
