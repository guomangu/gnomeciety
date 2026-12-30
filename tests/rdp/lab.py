"""Run the Shell transition against private Mutter EIS and PipeWire, without network."""

import json
import os
import select
import shutil
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

from gi.repository import Gio, GLib

if len(sys.argv) == 1 or sys.argv[1] in ('--windows', '--tiler', '--dell'):
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    native = os.getenv("DD_LAB_MUTTER_DIR", "")
    strict = bool(native) or mode in ("--dell", "--tiler")
    tiler = "o-tiling@oliwebd.github.com"
    panel = "dash-to-panel@jderose9.github.com" if mode == '--dell' and os.getenv("DD_LAB_PANEL") == "1" else ""
    with tempfile.TemporaryDirectory(prefix="dd-rdp.") as home:
        os.mkdir(home + "/run", 0o700)
        if mode in ('--tiler', '--dell'):
            source = Path.home() / '.local/share/gnome-shell/extensions' / tiler
            shutil.copytree(source, Path(home, '.local/share/gnome-shell/extensions', tiler))
        if panel:
            shutil.copytree(source.parent / panel, Path(home, '.local/share/gnome-shell/extensions', panel))
        result = sp.run(
            ["dbus-run-session", "--", "python3", "-u", __file__, "private"],
            timeout=85 if mode == '--dell' else 65,
            stderr=sp.PIPE if strict else None,
            env=dict(
                HOME=home,
                DD_HOME=home,
                DD_LAB_MUTTER_DIR=str(Path(native).resolve()) if native else "",
                DD_WINDOWS=mode,
                DD_LAB_PANEL=panel,
                GTK_A11Y='none',
                GSK_RENDERER='cairo',
                XDG_RUNTIME_DIR=home + "/run",
                PATH="/usr/bin:/bin",
                GSETTINGS_BACKEND="keyfile",
                LIBGL_ALWAYS_SOFTWARE="1",
                LANG="C.UTF-8",
                GIO_USE_VFS="local",
            ),
        )
        if strict:
            sys.stderr.buffer.write(result.stderr)
            errors = [line for line in result.stderr.splitlines()
                      if b'assertion' in line and
                      (b'meta_workspace_get_work_area_for_monitor' in line or
                       b'meta_monitor_manager_get_logical_monitor_from_number' in line)]
            if errors:
                sys.exit(f"FAIL {mode}: {len(errors)} invalid monitor assertions")
            if b"Extension lab@example.org: Error:" in result.stderr:
                sys.exit("FAIL private extension error")
            if not result.returncode:
                print('PASS Shell', mode)
        sys.exit(result.returncode)
home = os.environ["DD_HOME"]
if not (
    home.startswith("/tmp/dd-rdp.")
    and home == os.getenv("HOME")
    and home + "/run" == os.getenv("XDG_RUNTIME_DIR")
    and not sys.flags.optimize
):
    sys.exit("Disposable session required")
children = []


def start(*args, **kw):
    p = sp.Popen(args, **kw)
    children.append(p)
    return p


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def call(name, path, method, args=None, iface=None):
    dest = "org.gnome.Mutter." + name
    return bus.call_sync(
        dest,
        path or "/" + dest.replace(".", "/"),
        iface or dest + (".Session" if path else ""),
        method,
        args,
        None,
        0,
        4000,
        None,
    ).unpack()


V = GLib.Variant


def seat(name, path):
    sender = name == "RemoteDesktop"
    dest = "org.gnome.Mutter." + name
    r, files = bus.call_with_unix_fd_list_sync(
        dest,
        path,
        dest + ".Session",
        "ConnectToEIS",
        V("(a{sv})", ({},)) if sender else None,
        None,
        0,
        3000,
        None,
        None,
    )
    fd = files.get(r.unpack()[0])
    p = start(
        os.environ["DD_SEAT"],
        str(fd),
        str(int(sender)),
        pass_fds=[fd],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
    )
    os.close(fd)

    if not select.select([p.stdout], [], [], 3)[0] or p.stdout.readline() != b"READY\n":
        raise RuntimeError("seat not ready")
    return p


def close(p):
    p.stdin.close()
    if p.wait(timeout=3) != 0:
        raise RuntimeError("seat exited unexpectedly")


def capture():
    name = "InputCapture"
    (path,) = call(name, None, "CreateSession", V("(u)", (3,)))
    serial, zones = call(name, path, "GetZones")
    assert zones == [(1280, 720, 0, 0)]
    p = seat(name, path)
    call(name, path, "AddBarrier", V("(u(iiii))", (serial, (0, 0, 0, 719))))
    call(name, path, "Enable")
    Path(home, "armed").touch(exist_ok=False)
    print("ARMED", flush=True)
    sys.stdin.buffer.read()
    time.sleep(0.25)  # Exit is intentionally slower than closing the control pipe.
    call(name, path, "Disable")
    call(name, path, "Close")
    close(p)
    Path(home, "armed").unlink()


def display(connected=None):
    rd, sc = "RemoteDesktop", "ScreenCast"
    (session,) = call(rd, None, "CreateSession")
    (sid,) = call(
        rd,
        session,
        "Get",
        V("(ss)", ("org.gnome.Mutter.RemoteDesktop.Session", "SessionId")),
        "org.freedesktop.DBus.Properties",
    )
    (cast,) = call(
        sc, None, "CreateSession", V("(a{sv})", ({"remote-desktop-session-id": V("s", sid)},))
    )
    (path,) = call(sc, cast, "RecordVirtual", V("(a{sv})", ({},)))
    nodes = []
    sub = bus.signal_subscribe(
        "org.gnome.Mutter.ScreenCast",
        "org.gnome.Mutter.ScreenCast.Stream",
        "PipeWireStreamAdded",
        path,
        None,
        0,
        lambda *a: nodes.append(a[5].unpack()[0]),
    )
    call(rd, session, "Start")
    limit = time.monotonic() + 4
    while not nodes and time.monotonic() < limit:
        GLib.MainContext.default().iteration(False)
        time.sleep(0.01)
    bus.signal_unsubscribe(sub)
    if not nodes:
        raise RuntimeError("PipeWire stream not created")
    p = None if connected else seat(rd, session)
    sink = start(
        "gst-launch-1.0",
        "-q",
        "pipewiresrc",
        "path=" + str(nodes[0]),
        "!",
        "video/x-raw,width=1366,height=768",
        "!",
        "fakesink",
    )
    if connected:
        connected()
        assert sink.poll() is None
    else:
        time.sleep(2)
        assert sink.poll() is None and Path(home, "added").exists()
        assert transition_pending(), "CLI can start while the monitor is visible"
        assert not Path(home, "armed").exists()
        Path(home, "added").unlink()
    sink.terminate()
    sink.wait(timeout=3)
    if p:
        close(p)
    call(rd, session, "Stop")
    time.sleep(0.6)


if sys.argv[1] == "input-share":
    capture()
    sys.exit(0)
identity = dict(pin="b" * 64, session="022d3264-83dd-4c7b-b717-e629165d2b95")
if sys.argv[1] == "display-probe":
    assert sys.argv[2:] == ["lab", identity["pin"]]
    print(json.dumps(identity))
    sys.exit(0)
if sys.argv[1] == "extend-display":
    flag = Path(home, "configured")
    assert sys.argv[2:] == (["lab", "--restore-pin", identity["pin"]] if flag.exists()
                            else ["lab", "--remember"])
    flag.touch()
    assert not Path(home, "armed").exists()
    Path(home, "request").touch()
    print(json.dumps(dict(state="START_REQUESTED", **identity)))
    sys.exit(0)
assert sys.argv[1] == "private"
sys.path.insert(0, str(Path.cwd()))
from dd.display_link import transition_pending
ext = Path(home, ".local/share/gnome-shell/extensions/lab@example.org")
ext.mkdir(parents=True)
(ext / "metadata.json").write_text(
    '{"uuid":"lab@example.org","name":"lab","description":"private","shell-version":["51"]}'
)
windows = os.environ.get('DD_WINDOWS')
enabled = ['lab@example.org']
if windows:
    if windows == '--tiler':
        enabled.insert(0, 'o-tiling@oliwebd.github.com')
    elif windows == '--dell':
        enabled.append('o-tiling@oliwebd.github.com')
    if os.getenv("DD_LAB_PANEL"):
        enabled.append(os.environ["DD_LAB_PANEL"])
    for key in ("dynamic-workspaces", "workspaces-only-on-primary"):
        sp.run(["gsettings", "set", "org.gnome.mutter", key,
                "true" if windows in ("--tiler", "--dell") else "false"], check=True)
    for name in ("retiredDisplay", "parkWindows", "tilingGuard", "tilingTopology", "virtualPanel"):
        shutil.copyfile(Path("extension", name + ".js"), ext / (name + ".js"))
    shutil.copyfile(Path(__file__).with_name("windows.js"), ext / "extension.js")
else:
    for name in ("inputShare", "displayLink", "displayResume", "fullscreen", "errors", "bridge"):
        shutil.copyfile(Path("extension", name + ".js"), ext / (name + ".js"))
    shutil.copyfile(str(Path(__file__).with_name("driver.js")), ext / "extension.js")
    cli = Path(home, "distributed-desktops")
    cli.write_text('#!/bin/sh\nexec /usr/bin/python3 -u "$DD_LAB_SCRIPT" "$@" 2>>"$HOME/errors"\n')
    cli.chmod(0o700)
os.environ["PATH"] = home + ":" + os.environ["PATH"]
os.environ["DD_LAB_SCRIPT"] = str(Path(__file__).resolve())
os.environ["DD_SEAT"] = str(Path("build/rdptest/seat").resolve())
sp.run(
    ["gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(enabled)], check=True
)
sp.run(
    ["gsettings", "set", "org.gnome.shell", "welcome-dialog-last-shown-version", "99.0"], check=True
)
try:
    start("pipewire")
    start("wireplumber")
    native = os.environ["DD_LAB_MUTTER_DIR"]
    shell_env = os.environ.copy()
    if native:
        shell_env["LD_LIBRARY_PATH"] = native
    shell = start(
        "gnome-shell",
        "--headless",
        "--wayland",
        "--no-x11",
        "--wayland-display=wayland-rdp",
        "--virtual-monitor=1280x720",
        *(["--virtual-monitor=1024x768"] if windows == '--dell' else []),
        env=shell_env,
    )
    limit = time.monotonic() + (75 if windows == "--dell" else 55)
    count = 0
    def await_flag(name):
        marker = Path(home, name)
        while time.monotonic() < limit and shell.poll() is None:
            if native and marker.exists():
                loaded = Path(f"/proc/{shell.pid}/maps").read_text()
                assert native + "/libmutter-51.so." in loaded, "wrong Mutter loaded"
            if Path(home, "failed").exists():
                raise RuntimeError("Window verification failed")
            if marker.exists():
                return
            time.sleep(.05)
        raise RuntimeError("Missing " + name)

    if windows:
        await_flag('ready')
        for cycle in ('empty', 'occupied'):
            display(lambda: await_flag(cycle + '-ready'))
            await_flag(cycle + '-checked')
        if windows == "--windows" and not native:
            print('PASS windows', windows)
        sys.exit(0)
    while time.monotonic() < limit and shell.poll() is None:
        if Path(home, "request").exists():
            Path(home, "request").unlink()
            time.sleep(0.25)
            assert transition_pending(), "CLI can start during RDP negotiation"
            display()
            count += 1
        if Path(home, "done").exists() and not Path(home, "armed").exists():
            assert count == 3
            print("PASS", count)
            break
        time.sleep(0.05)
    else:
        raise RuntimeError("No completed transition")
finally:
    if Path(home, "errors").exists():
        print(Path(home, "errors").read_text())
    for p in reversed(children):
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2)
            except sp.TimeoutExpired:
                p.kill()
                p.wait()
