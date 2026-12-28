"""Opt-in GNOME Desktop Sharing → one previously saved Remmina profile."""
import hashlib
import os
from pathlib import Path

from gi.repository import Gio, GLib

from . import core, display_link, shell_settings


def settings():
    prefs = shell_settings.settings()
    core._require(prefs is not None, "SCHEMA_UNAVAILABLE")
    return prefs


def target(alias, host):
    core._require(host and not host.get("simulated") and not host.get("wan_enabled")
                  and "workspaces.list" in host["permissions"], "DENIED")
    core._require(core._id(alias) and host.get("control_key"), "CONTROL_KEY_MISSING")
    endpoint = "\0".join(host[key] for key in ("user", "address", "interface", "control_key"))
    return alias + "@" + hashlib.sha256(endpoint.encode()).hexdigest()


def consent(alias, action):
    core._require(core._id(alias) and action in ("allow", "deny"), "DENIED")
    prefs = settings()
    current = list(prefs.get_strv("rdp-send"))
    remaining = [k for k in current if not k.startswith(alias + "@")]
    if action == "allow":
        remaining.append(target(alias, core.hosts().get(alias)))
    core._require(prefs.set_strv("rdp-send", remaining), "SETTINGS_READ_ONLY")
    Gio.Settings.sync()
    return {"state": "UPDATED"}


def _secret():
    core._require(not os.getenv("G_DBUS_DEBUG"), "RDP_KEYRING")
    import gi
    gi.require_version("Secret", "1")
    from gi.repository import Secret
    return Secret


def valid(value):
    return isinstance(value, str) and 0 < len(value) <= 1024 and "\0" not in value


def outgoing(alias, host):
    # Called only after authenticated SSH, peer readiness and explicit local opt-in.
    core._require(core.hosts().get(alias) == host and
                  target(alias, host) in settings().get_strv("rdp-send"), "PROFILE_CHANGED")
    schema = Gio.SettingsSchemaSource.get_default().lookup("org.gnome.desktop.remote-desktop.rdp", True)
    core._require(schema and Gio.Settings.new_full(schema, None, None).get_boolean("enable"), "RDP_KEYRING")
    try:
        api = _secret()
        schema = api.Schema.new("org.gnome.RemoteDesktop.RdpCredentials", api.SchemaFlags.NONE, {})
        item = api.password_lookup_sync(schema, {}, None)
        data = GLib.Variant.parse(GLib.VariantType.new("a{sv}"), item, None, None).unpack()
        if valid(data.get("username")) and valid(data.get("password")):
            return [data["username"], data["password"]]
    except Exception:
        pass
    raise ValueError("RDP_KEYRING")


def profile():
    from . import backend
    peer, ip = display_link.origin()
    backend._session_bus().call_sync(
        "org.gnome.Shell", "/org/example/DistributedDesktops1/Bridge",
        "org.example.DistributedDesktops1.Bridge1", "CheckDisplaySync",
        GLib.Variant("(ss)", (peer, ip)), GLib.VariantType.new("()"),
        Gio.DBusCallFlags.NO_AUTO_START, 2500, None)
    # _session_bus has validated this user's local socket even under SSH.
    os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")
    folder = Path(GLib.get_user_data_dir()) / "remmina"
    path = display_link.destination(ip, folder)
    core._require(not path.startswith("rdp://"), "RDP_PROFILE")
    data = GLib.KeyFile()
    data.load_from_file(path, GLib.KeyFileFlags.NONE)
    core._require(data.get_string("remmina", "password") == ".", "RDP_PROFILE")
    return path, data.get_string("remmina", "username")


def prepare():
    try:
        profile()
        _secret()
    except GLib.Error as error:
        raise ValueError("RDP_ACCESS" if Gio.DBusError.is_remote_error(error)
                         else "RDP_PROFILE") from None
    except ImportError:
        raise ValueError("RDP_KEYRING") from None
    return {"capabilities": ["display.connect", "display.sync"]}


def save(pair):
    core._require(isinstance(pair, list) and len(pair) == 2 and all(map(valid, pair)), "DENIED")
    try:
        path, user = profile()
        core._require(pair[0] == user, "RDP_PROFILE")
        api = _secret()
        fields = {key: api.SchemaAttributeType.STRING for key in ("filename", "key")}
        schema = api.Schema.new("org.remmina.Password", api.SchemaFlags.NONE, fields)
        attrs = {"filename": path, "key": "password"}
        if api.password_store_sync(schema, attrs, api.COLLECTION_DEFAULT,
                                   "Remmina · " + Path(path).stem, pair[1], None):
            return
    except ValueError as exc:
        if str(exc) == "RDP_PROFILE":
            raise ValueError("RDP_PROFILE") from None
    except Exception:
        pass
    raise ValueError("RDP_KEYRING")
