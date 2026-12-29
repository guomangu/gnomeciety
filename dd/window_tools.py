"""Local preferences only. No peer request calls these operations."""
import json
import os
from pathlib import Path
import stat
import tempfile

FLOAT = ({"class": "^steam_app_49520$"}, {"title": r"^Borderlands 2 \(32-bit, DX9\)$"})
BLUR = ("steam_app_49520", "title:Borderlands 2 (32-bit, DX9)")


def floating(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_size > 262144 or path.parent.is_symlink()):
        raise ValueError("INVALID_CONFIG")
    raw = path.read_bytes()
    config = json.loads(raw)
    rules = config.get("float") if isinstance(config, dict) else None
    if not isinstance(rules, list) or not all(isinstance(r, dict) for r in rules):
        raise ValueError("INVALID_CONFIG")
    for entry in FLOAT:
        if entry not in rules:
            rules.append(entry)
    if config == json.loads(raw):
        return "present"
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix="before-49520-",
                                     suffix=".bak", delete=False) as backup:
        backup.write(raw)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write((json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode())
    try:
        if path.lstat().st_ino != info.st_ino or path.is_symlink() or path.read_bytes() != raw:
            raise ValueError("CONFIG_CHANGED")
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return "changed"


def blur():
    from gi.repository import Gio, GLib
    uuid = "blur-my-shell@aunetx"
    schema_id = "org.gnome.shell.extensions.blur-my-shell.applications"
    for root in [GLib.get_user_data_dir(), *GLib.get_system_data_dirs()]:
        folder = Path(root) / "gnome-shell/extensions" / uuid / "schemas"
        if not (folder / "gschemas.compiled").is_file():
            continue
        source = Gio.SettingsSchemaSource.new_from_directory(str(folder), None, False)
        schema = source.lookup(schema_id, False)
        if schema and all(schema.has_key(k) for k in ("blacklist", "enable-all")):
            settings = Gio.Settings.new_full(schema, None, None)
            if not settings.get_boolean("enable-all"):
                return "selective"
            old = settings.get_strv("blacklist")
            new = old + [rule for rule in BLUR if rule not in old]
            if new == old:
                return "present"
            if not settings.set_strv("blacklist", new):
                raise ValueError("CONFIG_IO_ERROR")
            Gio.Settings.sync()
            if settings.get_strv("blacklist") != new:
                raise ValueError("CONFIG_IO_ERROR")
            return "changed"
    return "missing"


def run(action):
    from gi.repository import GLib
    if os.getenv("DD_SIMULATE") == "1":
        return {"status": "simulation"}
    if action == "float-game":
        path = Path(GLib.get_user_config_dir()) / "o-tiling/config.json"
        status = floating(path) if path.exists() else "missing"
    elif action == "exclude-blur":
        status = blur()
    elif action == "fit-codex":
        from .codex_frame import fit
        status = fit()
    else:
        raise ValueError("INVALID_CONFIG")
    return {"status": status}
