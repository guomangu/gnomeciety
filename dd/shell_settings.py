"""Locate the schema shipped with this installation without launching the Shell."""
from pathlib import Path

from gi.repository import Gio

SCHEMA = "org.gnome.shell.extensions.distributed-desktops"


def settings():
    root = Path(__file__).resolve().parents[1]
    folders = [root / "schemas", root / "extension/schemas",
               root.parent.parent / "share/gnome-shell/extensions/distributed-desktops@example.org/schemas"]
    for folder in folders:
        if (folder / "gschemas.compiled").is_file():
            source = Gio.SettingsSchemaSource.new_from_directory(str(folder), None, False)
            schema = source.lookup(SCHEMA, False)
            if schema:
                return Gio.Settings.new_full(schema, None, None)
    return None
