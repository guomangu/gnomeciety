"""Request a reverse RDP connection over an existing, authenticated LAN channel."""
from ipaddress import IPv4Address
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess

from gi.repository import Gio, GLib

from . import core


def address(raw):
    try:
        ip = IPv4Address(raw)
    except ValueError:
        raise ValueError("DENIED") from None
    core._require(any(ip in net for net in core.NETWORKS[:3]), "DENIED")
    return str(ip)


def virtual_active():
    """Only active logical outputs count. Headless Mutter can be entirely virtual."""
    from . import backend
    name = "org.gnome.Mutter.DisplayConfig"
    try:
        _, _, logical, _ = backend._session_bus().call_sync(
            name, "/org/gnome/Mutter/DisplayConfig", name, "GetCurrentState",
            None, None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None).unpack()
        outputs = [bool(re.fullmatch(r"Meta-\d+", spec[0]))
                   for row in logical for spec in row[5]]
    except (GLib.Error, ValueError, IndexError, TypeError) as exc:
        raise ValueError("BRIDGE_ERROR") from exc
    return any(outputs) and not all(outputs)


def transition_pending():
    """Read the Shell handoff while holding the same lock as display.connect."""
    from . import backend
    try:
        pending, = backend._session_bus().call_sync(
            "org.gnome.Shell", "/org/example/DistributedDesktops1/Bridge",
            "org.example.DistributedDesktops1.Bridge1", "DisplayTransition",
            None, GLib.VariantType.new("(b)"), Gio.DBusCallFlags.NO_AUTO_START,
            1500, None).unpack()
        return pending
    except GLib.Error as exc:
        # Older or disabled extensions have no transition coordinator.
        if Gio.DBusError.get_remote_error(exc) in (
                "org.freedesktop.DBus.Error.UnknownMethod",
                "org.freedesktop.DBus.Error.UnknownObject",
                "org.freedesktop.DBus.Error.UnknownInterface"):
            return False
        raise ValueError("BRIDGE_ERROR") from exc


def _pin(host):
    from . import backend, input_profiles
    config = core.config()
    backend.require_display_host(config["hosts"].get(host))
    try:
        return input_profiles.binding(config, host, "display", None)
    except subprocess.TimeoutExpired:
        raise ValueError("HOST_OFFLINE") from None


def _probe_session(host, pin):
    from . import backend
    reply = backend.call(host, dict(v=1, op="workspaces.list", id=secrets.token_hex(16)))
    session = reply.get("session")
    if not isinstance(session, str) or not re.fullmatch("[0-9a-f-]{36}", session):
        raise ValueError("BRIDGE_ERROR")
    return {"pin": pin, "session": session}


def probe(host, expected=None):
    """Identify this endpoint before pausing an unrelated active input share."""
    pin = _pin(host)
    if expected is not None and expected != pin:
        raise ValueError("IDENTITY_CHANGED")
    return _probe_session(host, pin)


def request(host, sync=False, *, remember=False, restore_pin=None, alongside=False):
    from . import backend, input_share
    # Reject unauthorized hosts before probing local session state. backend.call
    # rechecks the live config immediately before the network operation.
    backend.require_display_host(core.hosts().get(host))
    with input_share.seat_lock() as acquired:
        if not acquired or (virtual_active() and not alongside):
            return {"state": "BUSY"}
        data = {}
        retry_pin = None
        q = dict(v=1, op="display.connect", id=secrets.token_hex(16))
        if restore_pin is not None:
            if sync:
                raise ValueError("DENIED")
            data = probe(host, restore_pin)
            q["restore"] = True
        elif remember:
            pin = None
            try:
                pin = _pin(host)
                data = _probe_session(host, pin)
            except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                # A newly booted peer may only become ready during the manual request.
                if str(exc) in {"HOST_OFFLINE", "SSH_REFUSED", "ROUTE_MISMATCH", "SESSION_LOCKED",
                                "SESSION_BUS_UNAVAILABLE", "SHELL_UNAVAILABLE", "BRIDGE_UNAVAILABLE",
                                "BRIDGE_TIMEOUT", "BRIDGE_ERROR"}:
                    retry_pin = pin
        response = backend.call(host, q, sync_rdp=sync)
        if retry_pin and response["state"] in ("START_REQUESTED", "WAITING"):
            # Only re-read identity and session. Never resend display.connect.
            try:
                data = probe(host, retry_pin)
            except (ValueError, OSError, subprocess.TimeoutExpired):
                pass  # Keep the manual result without saving an unverified target.
        return {"state": response["state"], **data}


def origin():
    peer = os.getenv("DD_PEER_ID", "")
    ssh = os.getenv("SSH_CONNECTION", "").split()
    core._require(len(ssh) == 4 and core._id(peer)
                  and "workspaces.list" in core.peer_permissions(), "DENIED")
    return peer, address(ssh[0])


def receive(*, restore=False):
    from . import backend
    peer, source = origin()
    try:
        state, = backend._session_bus().call_sync(
            "org.gnome.Shell", "/org/example/DistributedDesktops1/Bridge",
            "org.example.DistributedDesktops1.Bridge1", "RestoreDisplay" if restore else "ConnectDisplay",
            GLib.Variant("(ss)", (peer, source)), GLib.VariantType.new("(s)"),
            Gio.DBusCallFlags.NO_AUTO_START, 3500, None).unpack()
    except GLib.Error as exc:
        code = backend._BRIDGE_ERRORS.get(Gio.DBusError.get_remote_error(exc), "BRIDGE_ERROR")
        raise ValueError(code) from None
    return {"state": state}


def destination(ip, directory):
    # Inspect only locally saved profiles. No path, login or server supplied in the RPC.
    target = address(ip)
    matches = []
    for path in directory.glob("*.remmina"):
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid():
                continue
            data = GLib.KeyFile()
            data.load_from_file(str(path), GLib.KeyFileFlags.NONE)
            server = data.get_string("remmina", "server").strip()
            if (data.get_string("remmina", "protocol") == "RDP"
                    and server in (target, target + ":3389", target + ":3390")):
                matches.append(path)
        except (OSError, GLib.Error):
            continue
    if len(matches) > 1:
        raise ValueError("AMBIGUOUS_PROFILE")
    return str(matches[0]) if matches else "rdp://" + target


def view_command(ip, verified):
    """A view from this machine, distinct from the reverse display service."""
    binary = shutil.which("remmina")
    core._require(binary, "REMMINA_MISSING")
    target = destination(ip, Path(GLib.get_user_data_dir()) / "remmina")
    if target.startswith("rdp://"):
        return [binary, "--new", "--protocol=RDP", "--server=" + address(ip)], False
    # Never connect to an unverified source, even with saved credentials.
    return [binary, "--connect" if verified else "--edit", target], verified


def start(ip, *, saved_only=False):
    binary = shutil.which("remmina")
    core._require(binary and os.getenv("WAYLAND_DISPLAY"), "BACKEND_MISSING")
    target = destination(ip, Path(GLib.get_user_data_dir()) / "remmina")
    if saved_only and target.startswith("rdp://"):
        raise ValueError("PROFILE_CHANGED")
    # Local hint for the Shell only. Never include it in the peer response.
    profile = ip
    if not target.startswith("rdp://"):
        data = GLib.KeyFile()
        try:
            data.load_from_file(target, GLib.KeyFileFlags.NONE)
            profile = data.get_string("remmina", "name").strip() or ip
        except GLib.Error:
            pass
    subprocess.Popen([binary, "--enable-fullscreen", "--connect", target],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return {"state": "START_REQUESTED", "profile": profile}


def access(peer, action, source=None):
    """Provision the same revocable, peer-and-address-bound grant as the Acer menu."""
    from . import pair_keys, shell_settings
    core._require(core._id(peer) and os.getenv("DD_SIMULATE") != "1", "DENIED")
    core._require(action in ("allow", "deny", "show"))
    prefs = shell_settings.settings()
    core._require(prefs is not None, "SCHEMA_UNAVAILABLE")
    before = list(prefs.get_strv("display-peers"))
    others = [grant for grant in before if not grant.startswith(peer + "@")]
    after = list(others)
    if action == "deny":
        grants = prefs.get_strv("rdp-receive")
        core._require(prefs.set_strv("rdp-receive", [k for k in grants if not k.startswith(peer + "@")]), "SETTINGS_READ_ONLY")
        Gio.Settings.sync()
    if action == "allow":
        core._require("workspaces.list" in core.config()["peer_permissions"].get(peer, []), "DENIED")
        ip = address(source) if source else pair_keys.control_source(peer)
        after.append(peer + "@" + ip)
    elif action == "show":
        after = before
    if after != before:
        core._require(prefs.set_strv("display-peers", after), "SETTINGS_READ_ONLY")
        Gio.Settings.sync()
        core._require(list(prefs.get_strv("display-peers")) == after, "SETTINGS_WRITE_FAILED")
    pinned = [grant.split("@", 1)[1] for grant in after if grant.startswith(peer + "@")]
    profile = "not_authorized"
    if pinned:
        try:
            target = destination(pinned[0], Path(GLib.get_user_data_dir()) / "remmina")
            profile = "quick_connect" if target.startswith("rdp://") else "saved"
        except ValueError:
            profile = "ambiguous_or_invalid"
    return {"peer": peer, "automatic": bool(pinned), "remmina_profile": profile,
            "share": prefs.get_boolean("share"), "changed": after != before}
