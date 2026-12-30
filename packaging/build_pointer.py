"""Build the opt-in KWin 6.8.4 plugin with a verified upstream private header."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys
import urllib.request

root = Path("build/kwin")
root.mkdir(parents=True, exist_ok=True)
header = root / "wayland_backend.h"
url = "https://raw.githubusercontent.com/KDE/kwin/v6.8.4/src/backends/wayland/wayland_backend.h"
digest = "f52236f766ef6a0ab0a036335f829953dcda7fade218ceefa9a381e04fba2145"
if sys.argv[1:] == ["--fetch"]:
    with urllib.request.urlopen(url, timeout=20) as response:
        data = response.read(65536)
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("En-tête KWin inattendu")
    header.write_bytes(data)
if not header.is_file() or hashlib.sha256(header.read_bytes()).hexdigest() != digest:
    sys.exit("Préparer KWin avec python3 packaging/build_pointer.py --fetch")
sdk = Path(os.getenv("DD_KWIN_SDK", "/usr"))
include = sdk / "include"
if '#define KWIN_PLUGIN_VERSION_STRING "6.8.4"' not in (include / "kwin/config-kwin.h").read_text():
    sys.exit("Ce module privé nécessite kwin-devel 6.8.4")
flags = ["-I" + str(include / folder) for folder in (
    "kwin", "KF6/KConfig", "KF6/KConfigCore", "KWayland", "qt6", "qt6/QtCore",
    "qt6/QtGui", "qt6/QtWidgets", "qt6/QtQml")]
source = "native/ddpointer.cpp"
subprocess.run([sdk / "lib64/qt6/libexec/moc", *flags, source, "-o", root / "ddpointer.moc"], check=True)
out = root / "kwin/plugins/ddpointer.so"
out.parent.mkdir(parents=True, exist_ok=True)
subprocess.run([*shlex.split(os.getenv("CXX", "g++")), "-std=c++23", "-O2", "-Wall", "-Wextra",
                "-fvisibility=hidden", "-fPIC", "-shared", "-Wl,-z,defs,-z,relro,-z,now",
                *flags, "-I" + str(root), source, "-o", out, "-l:libkwin.so.6",
                "-l:libKWaylandClient.so.6", "-l:libwayland-client.so.0",
                "-l:libQt6Core.so.6", "-l:libQt6Gui.so.6", "-l:libQt6Widgets.so.6"], check=True)
