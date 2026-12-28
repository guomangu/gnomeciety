"""Refuse to replace unmanaged files, including changed installed files."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

prefix = Path.home() / ".local"
manifest = prefix / "libexec/distributed-desktops/manifest.json"
if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-" for c in str(prefix)):
    sys.exit("Chemin HOME incompatible avec les unités de session")
old = json.loads(manifest.read_text()) if manifest.exists() else {}


def digest(file):
    if file.is_symlink():
        return "link:" + os.readlink(file)
    return hashlib.sha256(file.read_bytes()).hexdigest()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    new = {}
    if sys.argv[1] != "uninstall":
        subprocess.run([sys.executable, "packaging/build.py", tmp, str(prefix)], check=True)
        new = {str(p.relative_to(root)):digest(p) for p in root.rglob("*") if p.is_file()}
    for key in sorted(old.keys() | new.keys()):
        path = prefix / key
        if ".." in Path(key).parts or Path(key).is_absolute() or not path.parent.resolve().is_relative_to(prefix.resolve()):
            sys.exit("Chemin hors installation")
        if os.path.lexists(path) and old.get(key) != digest(path):
            sys.exit(f"Fichier étranger ou modifié, opération refusée : {path}")
        print("installer" if key in new else "retirer", path, ("lien" if (root / key).is_symlink() else oct((root / key).stat().st_mode & 0o777)) if key in new else "")
    if sys.argv[1] == "preview":
        sys.exit()
    for key in old.keys() - new.keys():
        (prefix / key).unlink(missing_ok=True)
    for key in new:
        path = prefix / key
        path.parent.mkdir(parents=True, exist_ok=True)
        src = root / key
        with tempfile.TemporaryDirectory(dir=path.parent) as stage:
            staged = Path(stage) / "file"
            if src.is_symlink():
                staged.symlink_to(os.readlink(src))
            else:
                staged.write_bytes(src.read_bytes())
                staged.chmod(0o755 if os.access(src, os.X_OK) else 0o644)
            staged.replace(path)
    if new:
        manifest.write_text(json.dumps(new, indent=2))
    else:
        manifest.unlink(missing_ok=True)
