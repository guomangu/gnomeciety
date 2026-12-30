import subprocess as sp, os, tempfile, time, sys, pathlib
if not os.getenv('LAB_HOME'):
    with tempfile.TemporaryDirectory(prefix="dd-lab.") as t:
        os.mkdir(t+"/run",0o700)
        sys.exit(sp.call(["dbus-run-session","--","python3",__file__],env=dict(HOME=t,LAB_HOME=t,XDG_RUNTIME_DIR=t+"/run",PATH="/usr/bin:/bin",LANG="C.UTF-8",GSETTINGS_BACKEND="keyfile",LIBGL_ALWAYS_SOFTWARE="1",GIO_USE_VFS="local")))
root=pathlib.Path("build/kwin").resolve()
if not (os.environ["HOME"].startswith("/tmp/dd-lab.") and os.environ["HOME"] == os.environ["LAB_HOME"]
        and os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"):
    sys.exit("Use the disposable lab only")
sys.path.insert(0, str(pathlib.Path.cwd()))
from dd.native_pointer import request
os.environ["DD_TEST_HOME"]=os.environ["HOME"]
ext=pathlib.Path.home()/".local/share/gnome-shell/extensions/lab@example.org"
ext.mkdir(parents=True)
(ext/"metadata.json").write_text('{"uuid":"lab@example.org","name":"lab","description":"private","shell-version":["51"]}')
(ext/"extension.js").write_bytes(pathlib.Path("tests/kwin/lab.js").read_bytes())
sp.run(["gsettings","set","org.gnome.shell","enabled-extensions","['lab@example.org']"],check=True)
sp.run(["gsettings","set","org.gnome.shell","welcome-dialog-last-shown-version","99.0"],check=True)
with open(root/"shell.log","w") as log:
    shell=sp.Popen(["gnome-shell","--headless","--wayland","--no-x11","--wayland-display=wayland-lab","--virtual-monitor=1280x720"],stdout=log,stderr=log)
try:
    time.sleep(4)
    env=dict(os.environ,WAYLAND_DISPLAY="wayland-lab",QT_PLUGIN_PATH=str(root)+":"+str(root/"fixture"),DD_POINTER_OWNER=str(os.getpid()),WAYLAND_DEBUG="client")
    with open(root/"kwin.log","w") as out:
        k=sp.Popen(["dbus-run-session","--","kwin_wayland","--wayland-display","wayland-lab","--socket","dd-lab","--output-count","1","--fullscreen","true","--no-global-shortcuts","--no-kactivities","--no-lockscreen","--exit-with-session","bash tests/kwin/relay.sh"],env=env,stdout=out,stderr=out)
        time.sleep(4)
        pid=int(pathlib.Path(f"/proc/{k.pid}/task/{k.pid}/children").read_text().split()[-1])
        states = []
        for capture in (True, True, True, False, True, True, False):
            states.append(request(pid, capture))
            time.sleep(.3)
        print(states)
        if k.wait(timeout=18) or states[-2:] != ["locked", "free"]:
            sys.exit("KWin lock/release failed")
        trace = (root / "kwin.log").read_text()
        for marker in ("DD_POINTER_READY", "DD_POINTER_LOCKED", "DD_POINTER_FREE",
                       "DD_POINTER_RELATIVE", "NATIVE PASS", ".relative_motion("):
            if marker not in trace:
                sys.exit("Missing " + marker)
        print(next(line for line in trace.splitlines() if "NATIVE PASS" in line))
finally:
    shell.terminate()
    shell.wait(timeout=5)
