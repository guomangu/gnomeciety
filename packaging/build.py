"""Build under a temporary prefix. Do not use a real home for packaging."""
from pathlib import Path
from shutil import copy2
import json
import subprocess
import sys
import zipfile

root = Path(sys.argv[1])
prefix = sys.argv[2]
name = "distributed-desktops"
meta = json.loads(Path("extension/metadata.json").read_text())
ext = root / "share/gnome-shell/extensions" / meta["uuid"]


def copy(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    copy2(src, dest)


for src in Path("extension").rglob("*"):
    if src.suffix in (".js", ".json", ".xml", ".css", ".svg", ".ui"):
        copy(src, ext / src.relative_to("extension"))
subprocess.run(["glib-compile-schemas", "--strict", ext / "schemas"], check=True)
for po in Path("extension/po").glob("*.po"):
    dest = ext / "locale" / po.stem / "LC_MESSAGES/distributed-desktops.mo"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["msgfmt", "-o", dest, po], check=True)

if prefix == "/usr":
    Path("build").mkdir(exist_ok=True)
    with zipfile.ZipFile("build/" + meta["uuid"] + ".shell-extension.zip", "w",
                         zipfile.ZIP_DEFLATED) as out:
        for path in sorted(ext.rglob("*")):
            # GNOME 44+ compiles the source schema on ZIP installation.
            # The RPM and direct installation still need the local cache.
            if path.is_file() and path.name != "gschemas.compiled":
                out.write(path, path.relative_to(ext))

lib = root / "libexec" / name
copy(Path(name), lib / name)
copy(ext / "locale/en/LC_MESSAGES/distributed-desktops.mo", lib / "locale/en/LC_MESSAGES/distributed-desktops.mo")
copy(Path("target/release/dd-preflight"), lib / "dd-preflight")
for src in Path("dd").glob("*.py"):
    copy(src, lib / src)
binary = root / "bin" / name
binary.parent.mkdir(exist_ok=True)
binary.symlink_to("../libexec/distributed-desktops/distributed-desktops")
copy(Path("packaging/distributed-desktops-pair"), lib / "distributed-desktops-pair")
(binary.parent / "distributed-desktops-pair").symlink_to("../libexec/distributed-desktops/distributed-desktops-pair")
for src in Path("data").iterdir():
    if src.suffix not in (".service", ".desktop", ".ini"):
        continue
    folder = {".desktop":"share/applications", ".ini":"share/gnome-shell/search-providers",
              ".service":"share/dbus-1/services"}[src.suffix]
    if src.name == name + ".service":
        folder = "lib/systemd/user" if prefix == "/usr" else "share/systemd/user"
    dest = root / folder / src.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(src.read_text().replace("@BIN@", prefix + "/bin/" + name))
