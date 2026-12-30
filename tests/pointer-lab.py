"""Headless Mutter + real Wayland locks. SDL models KWin's titles and shortcut."""
from contextlib import chdir
import ctypes as c
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time


SCRIPT = Path(__file__).resolve()
DISPLAY = "wayland-pointer-lab"
PTR = c.c_void_p
WAYLAND = c.CDLL("libwayland-client.so.0")
WAYLAND.wl_proxy_marshal_flags.restype = PTR
WAYLAND.wl_proxy_marshal_flags.argtypes = [PTR, c.c_uint, PTR, c.c_uint, c.c_uint]
WAYLAND.wl_proxy_add_listener.argtypes = [PTR, PTR, PTR]
WAYLAND.wl_display_roundtrip.argtypes = [PTR]


def request(proxy, opcode, *args, create=None, destroy=False):
    """Wayland core v1 wire requests, using only public libwayland-client entry points."""
    interface = c.addressof(c.c_char.in_dll(WAYLAND, create + "_interface")) if create else None
    return PTR(WAYLAND.wl_proxy_marshal_flags(proxy, opcode, interface, 1, int(destroy), *args))


class Layer:
    """Full-size input-reactive subsurface on the SDL2 Wayland window."""
    def __init__(self, sdl, window):
        # SDL_SysWMinfo: SDL_version, SDL_SYSWM_TYPE, union beginning with display/surface.
        if c.sizeof(PTR) != 8:
            raise RuntimeError("This SDL2 WMInfo layout requires 64-bit pointers")
        info = (PTR * 32)()
        sdl.SDL_GetVersion(info)
        if not sdl.SDL_GetWindowWMInfo(window, info) or c.c_int.from_buffer(info, 4).value != 6:
            raise RuntimeError("SDL2 Wayland window required")
        display, self.parent = PTR(info[1]), PTR(info[2])
        registry = request(display, 1, None, create="wl_registry")
        self.globals = {}

        def bind(_data, _registry, number, name, _version):
            key = name.decode()
            if key in ("wl_compositor", "wl_subcompositor", "wl_shm"):
                self.globals[key] = request(registry, 0, number, name, 1, None, create=key)

        self.bind = c.CFUNCTYPE(None, PTR, PTR, c.c_uint, c.c_char_p, c.c_uint)(bind)
        self.remove = c.CFUNCTYPE(None, PTR, PTR, c.c_uint)(lambda *_: None)
        self.callbacks = (PTR * 2)(c.cast(self.bind, PTR), c.cast(self.remove, PTR))
        if WAYLAND.wl_proxy_add_listener(registry, self.callbacks, None) or WAYLAND.wl_display_roundtrip(display) < 0:
            raise RuntimeError("Wayland registry failed")
        size = 1280 * 720 * 4
        with os.fdopen(os.memfd_create("pointer-lab"), "wb") as file:
            file.truncate(size)
            pool = request(self.globals["wl_shm"], 0, None, file.fileno(), size, create="wl_shm_pool")
        self.buffer = request(pool, 0, None, 0, 1280, 720, 1280 * 4, 1, create="wl_buffer")
        request(pool, 1, destroy=True)
        self.show()

    def show(self):
        self.child = request(self.globals["wl_compositor"], 0, None, create="wl_surface")
        self.sub = request(self.globals["wl_subcompositor"], 1, None, self.child, self.parent, create="wl_subsurface")
        request(self.child, 1, self.buffer, 0, 0)  # attach
        request(self.child, 2, 0, 0, 1280, 720)  # damage
        request(self.child, 6)  # commit synchronously with parent
        request(self.parent, 6)

    def replace(self):
        request(self.sub, 0, destroy=True)
        request(self.child, 0, destroy=True)
        self.show()


def probe():
    prefix = "KDE Wayland Compositor WL-0 — Press right control "
    titles = [(prefix + suffix).encode() for suffix in ("key to grab pointer", "to ungrab pointer")]
    sdl = c.CDLL("libSDL2-2.0.so.0")
    sdl.SDL_GetError.restype = c.c_char_p
    sdl.SDL_CreateWindow.restype = sdl.SDL_GetWindowSurface.restype = PTR
    if sdl.SDL_Init(32):
        raise RuntimeError(sdl.SDL_GetError())
    try:
        window = PTR(sdl.SDL_CreateWindow(titles[0], 0, 0, 640, 480, 0x1005))
        if not window or not sdl.SDL_GetWindowSurface(window):
            raise RuntimeError(sdl.SDL_GetError())
        sdl.SDL_UpdateWindowSurface(window)
        layer = Layer(sdl, window)
        event = (c.c_int * 20)()
        toggles = clicks = 0
        replaced = False
        (Path.home() / "sdl-ready").touch()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            while sdl.SDL_PollEvent(event):
                if event[0] == 0x300 and event[4] == 228:  # SDL_KEYDOWN, right Ctrl
                    toggles += 1
                    if sdl.SDL_SetRelativeMouseMode(toggles % 2):
                        raise RuntimeError(sdl.SDL_GetError())
                    sdl.SDL_SetWindowTitle(window, titles[toggles % 2])
                if event[0] == 0x401:
                    clicks += 1
                if event[0] == 0x400 and event[7:9] == [50, 30] and toggles == 1 and not replaced:
                    layer.replace()
                    replaced = True
            sdl.SDL_UpdateWindowSurface(window)
            if toggles == 4 and clicks == 2 and replaced:
                return
            time.sleep(.015)
        raise RuntimeError(f"SDL clicks={clicks}, toggles={toggles}, replaced={replaced}")
    finally:
        sdl.SDL_Quit()


def verify(trace):
    events = []
    active = None
    removed = False
    for line in trace.splitlines():
        lock = re.search(r"zwp_locked_pointer_v1#(\d+)\.(locked|unlocked|destroy)\(", line)
        if lock:
            if lock[2] == "locked":
                active = lock[1]
            elif lock[2] == "destroy":
                if active != lock[1]:
                    raise RuntimeError("Destroyed an unrelated pointer lock")
                active = None
            events.append(lock[2])
        elif ".relative_motion(" in line:
            delta = line.split(".relative_motion(")[1].split(")")[0].split(",")
            events.append("move" if list(map(float, delta[2:4])) == [50, 30] else "other")
        elif re.search(r"wl_keyboard#\d+\.key\(\d+, \d+, 125, 1\)", line):
            events.append("super")
        elif active and re.search(r"wl_subsurface#\d+\.destroy\(", line):
            removed = True
        elif active and removed and ".get_subsurface(" in line:
            events.append("replace")
            removed = False
    expected = "locked move replace move move super destroy locked move super destroy".split()
    if events != expected:
        raise RuntimeError(f"Unexpected Wayland sequence {events}")
    print("LAB PASS", *events)


def session():
    home = Path.home()
    extension = home / ".local/share/gnome-shell/extensions/pointer-lab@example.org"
    if not extension.resolve().is_relative_to(home.resolve()):
        raise RuntimeError("Extension path escaped the temporary home")
    extension.mkdir(parents=True, exist_ok=False)
    shutil.copy(SCRIPT.with_suffix(".js"), extension / "extension.js")
    shutil.copy(SCRIPT.parents[1] / "extension/isolatedPointer.js", extension)
    (extension / "metadata.json").write_text(
        '{"uuid":"pointer-lab@example.org","name":"pointer-lab","description":"test","shell-version":["51"]}')
    for key, value in (("welcome-dialog-last-shown-version", "99.0"),
                       ("enabled-extensions", "['pointer-lab@example.org']")):
        subprocess.run(["gsettings", "set", "org.gnome.shell", key, value], check=True)
    with (home / "shell.log").open("w") as log:
        shell = subprocess.Popen(["gnome-shell", "--headless", "--wayland", "--no-x11",
                                  "--wayland-display=" + DISPLAY, "--virtual-monitor=1280x720"],
                                 stdout=log, stderr=log)
        try:
            for _ in range(60):
                if (Path(os.environ["XDG_RUNTIME_DIR"]) / DISPLAY).is_socket():
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("Headless Mutter not ready")
            time.sleep(2)
            env = dict(os.environ, WAYLAND_DEBUG="client", WAYLAND_DISPLAY=DISPLAY, SDL_VIDEODRIVER="wayland")
            result = subprocess.run([sys.executable, "-I", SCRIPT, "probe"], env=env,
                                    stderr=subprocess.PIPE, text=True, timeout=15)
            if result.returncode:
                raise RuntimeError(result.stderr[-1400:])
            verify(result.stderr)
        finally:
            shell.terminate()
            try:
                shell.wait(timeout=4)
            except subprocess.TimeoutExpired:
                shell.kill()
                shell.wait()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory(prefix="dd-pointer-") as home:
            (Path(home) / "run").mkdir(mode=0o700)
            # Short name even when a long worktree path is used as TMPDIR.
            with chdir(home):
                runtime = home + "/run" if len(home.encode()) < 72 else f"/proc/{os.getpid()}/cwd/run"
                env = dict(PATH="/usr/bin:/bin", HOME=home, DD_POINTER_HOME=home, LANG="C.UTF-8",
                           XDG_RUNTIME_DIR=runtime, GIO_USE_VFS="local", GSETTINGS_BACKEND="keyfile",
                           LIBGL_ALWAYS_SOFTWARE="1")
                run = subprocess.run(["timeout", "-k", "3s", "30s", "dbus-run-session", "--",
                                      sys.executable, "-I", SCRIPT, "session"],
                                     env=env, stderr=subprocess.PIPE, text=True, timeout=36)
                if run.returncode:
                    sys.exit(run.stderr[-2400:])
    elif (os.environ.get("DD_POINTER_HOME") == str(Path.home()) and Path.home().name.startswith("dd-pointer-")
          and Path.cwd() == Path.home().resolve() and os.environ.get("GSETTINGS_BACKEND") == "keyfile"
          and Path(os.environ["XDG_RUNTIME_DIR"]).resolve() == Path.home().resolve() / "run"):
        if sys.argv[1:] == ["session"]:
            session()
        elif sys.argv[1:] == ["probe"] and os.environ.get("WAYLAND_DISPLAY") == DISPLAY:
            probe()
        else:
            sys.exit("Unexpected test stage")
    else:
        sys.exit("Disposable test session required")
