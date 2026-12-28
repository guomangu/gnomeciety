"""Bounded checks of the current GNOME session. Never export window metadata."""
import json
import os
from pathlib import Path

from gi.repository import Gio, GLib

from . import backend

UUID = "distributed-desktops@example.org"
STATES = {1: "active", 2: "inactive", 3: "error", 4: "out_of_date", 5: "downloading",
          6: "initialized", 7: "deactivating", 8: "activating", 99: "uninstalled"}
ADVICE = {
    "SESSION_BUS_UNAVAILABLE": "Vérifier le bus de session du compte connecté sur l’hôte.",
    "SHELL_UNAVAILABLE": "Ouvrir une session GNOME avec le compte SSH sur l’hôte.",
    "BRIDGE_UNAVAILABLE": "Vérifier que l’extension Ordinateurs est active sur l’hôte.",
    "BRIDGE_ERROR": "Contrôler l’état de l’extension et le journal local de GNOME Shell.",
    "BRIDGE_TIMEOUT": "Vérifier que le bureau GNOME répond, puis réessayer.",
    "DENIED": "Vérifier le droit workspaces.list et le partage de la liste dans Réglages.",
    "SESSION_LOCKED": "Déverrouiller la session localement sur l’hôte.",
    "BACKEND_MISSING": "Tester le pont dans la session graphique de l’hôte et vérifier sa version.",
    "HOST_OFFLINE": "Vérifier le canal SSH de contrôle.",
    "HOST_KEY_CHANGED": "Comparer l’empreinte directement sur l’hôte avant toute nouvelle connexion.",
    "ROUTE_MISMATCH": "Vérifier la route et l’interface du profil.",
    "UNKNOWN_OUTCOME": "Vérifier le service utilisateur et le journal local.",
}


def extension_state():
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        info, = bus.call_sync("org.gnome.Shell", "/org/gnome/Shell",
                              "org.gnome.Shell.Extensions", "GetExtensionInfo",
                              GLib.Variant("(s)", (UUID,)), GLib.VariantType.new("(a{sv})"),
                              Gio.DBusCallFlags.NO_AUTO_START, 2500, None).unpack()
        return STATES.get(info.get("state"), "unknown") if info else "not_discovered"
    except (GLib.Error, OSError, TypeError, ValueError):
        return "unknown"


def failure(code):
    code = code if code in ADVICE else "UNKNOWN_OUTCOME"
    return {"ready": False, "error": code, "action": ADVICE[code]}


def files(data):
    folder = Path(data) / "gnome-shell/extensions" / UUID
    if not folder.is_dir():
        return "absent"
    try:
        meta = json.loads((folder / "metadata.json").read_bytes())
        if not isinstance(meta, dict) or meta.get("uuid") != UUID:
            return "invalid"
        if "51" not in meta.get("shell-version", []):
            return "unsupported"
    except (OSError, ValueError, TypeError, RecursionError):
        return "invalid"
    required = ("extension.js", "bridge.js", "prefs.js", "machines.js", "schemas/gschemas.compiled")
    return "present" if all((folder / name).is_file() for name in required) else "incomplete"


def inventory():
    return {"user": files(GLib.get_user_data_dir()), "system": files("/usr/share")}


def report():
    state = extension_state()
    installed = inventory()
    try:
        value = backend._bridge({"op": "workspaces.list"})
        result = {"ready": True, "workspace_count": len(value["workspaces"])}
    except ValueError as exc:
        result = failure(str(exc))
        if result["error"] == "BRIDGE_UNAVAILABLE":
            if state in ("not_discovered", "uninstalled"):
                if "present" in installed.values():
                    result["action"] = "Fichiers présents. Sauvegarder puis rouvrir la session GNOME de cet ordinateur."
                else:
                    result["action"] = "Vérifier les fichiers du RPM avec rpm -V distributed-desktops."
            elif state == "error":
                result["action"] = "Lire l’erreur dans gnome-extensions info " + UUID
            elif state in ("inactive", "initialized"):
                result["action"] = "Activer l’extension avec gnome-extensions enable " + UUID
    return dict(result, extension=state, files=installed, via_ssh=bool(os.getenv("SSH_CONNECTION")))
