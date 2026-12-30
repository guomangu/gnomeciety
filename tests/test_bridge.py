"""Exercise the GNOME bridge contract without opening a session bus."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib, GioUnix

from dd import __version__, backend


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.connect = backend._session_bus
        self.bus = self.enterContext(patch.object(backend, "_session_bus"))
        self.call = self.bus.return_value.call_sync
        self.read = dict(v=1, id="r1", op="workspaces.list")
        self.activate = dict(v=1, id="r2", op="workspace.activate",
                             session="session", workspace="w2", revision=7)

    def test_permissions_first(self):
        with patch.object(backend.core, "peer_permissions", return_value=[]):
            for query in (self.read, self.activate):
                with self.assertRaisesRegex(ValueError, "^DENIED$"):
                    backend._dispatch(query)
        self.bus.assert_not_called()

    def test_no_session_bus(self):
        self.bus.side_effect = self.connect
        failure = Gio.DBusError.new_for_dbus_error(
            "org.freedesktop.DBus.Error.NoServer", "private address")
        with (patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS="unix:path=/fake/bus"),
              patch.object(Gio, "bus_get_sync", side_effect=failure),
              self.assertRaisesRegex(ValueError, "^SESSION_BUS_UNAVAILABLE$")):
            backend._bridge(self.read)
        self.call.assert_not_called()

    def test_remote_errors_use_names_only(self):
        dbus = "org.freedesktop.DBus.Error."
        errors = {
            dbus + "ServiceUnknown": "SHELL_UNAVAILABLE",
            dbus + "NameHasNoOwner": "SHELL_UNAVAILABLE",
            dbus + "UnknownObject": "BRIDGE_UNAVAILABLE",
            dbus + "UnknownInterface": "BRIDGE_UNAVAILABLE",
            dbus + "UnknownMethod": "BRIDGE_UNAVAILABLE",
            dbus + "NoReply": "BRIDGE_TIMEOUT",
            "org.other.Failure": "BRIDGE_ERROR",
        }
        for code in ("DENIED", "STALE_WORKSPACE", "SESSION_LOCKED"):
            errors["org.example.DistributedDesktops1." + code] = code
        for name, expected in errors.items():
            with self.subTest(name=name):
                self.call.side_effect = Gio.DBusError.new_for_dbus_error(
                    name, "private details STALE_WORKSPACE SESSION_LOCKED DENIED")
                with self.assertRaisesRegex(ValueError, "^" + expected + "$"):
                    backend._bridge(self.read)

    def test_local_timeout(self):
        self.call.side_effect = GLib.Error.new_literal(
            Gio.io_error_quark(), "private details", Gio.IOErrorEnum.TIMED_OUT)
        with self.assertRaisesRegex(ValueError, "^BRIDGE_TIMEOUT$"):
            backend._bridge(self.read)

    def test_workspace_list_and_activation(self):
        self.call.return_value = GLib.Variant(
            "(sta(ssbu))", ("session", 7, [("w2", "Bureau", False, 3)]))
        self.assertEqual(backend._bridge(self.read), {
            "session": "session", "revision": 7,
            "workspaces": [dict(id="w2", name="Bureau", active=False, windows=3)]})
        self.assertEqual(self.call.call_args.args[3], "List")
        self.call.return_value = GLib.Variant("(b)", (True,))
        self.assertEqual(backend._bridge(self.activate), {"active": "w2"})
        args = self.call.call_args.args
        self.assertEqual(args[3], "Activate")
        self.assertEqual(args[4].unpack(), ("session", "w2", 7))
        self.assertEqual(args[6], Gio.DBusCallFlags.NO_AUTO_START)
        self.assertEqual(args[7], 3000)
        self.call.return_value = GLib.Variant("(b)", (False,))
        with self.assertRaisesRegex(ValueError, "^STALE_WORKSPACE$"):
            backend._bridge(self.activate)

    def test_ssh_runtime_validation(self):
        import stat
        from types import SimpleNamespace

        directory = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=1000)
        socket = SimpleNamespace(st_mode=stat.S_IFSOCK | 0o600, st_uid=1000)
        with (patch.dict(os.environ, SSH_CLIENT="demo", clear=True),
              patch.object(os, "getuid", return_value=1000),
              patch.object(backend.Path, "lstat") as metadata,
              patch.object(Gio.DBusConnection, "new_for_address_sync") as connect):
            for bad_directory, bad_socket in [
                (SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_uid=1000), socket),
                (directory, SimpleNamespace(st_mode=socket.st_mode, st_uid=2000)),
                (directory, directory),
            ]:
                metadata.side_effect = [bad_directory, bad_socket]
                with self.assertRaisesRegex(ValueError, "^SESSION_BUS_UNAVAILABLE$"):
                    self.connect()
            connect.assert_not_called()
            metadata.side_effect = [directory, socket]
            self.assertIs(self.connect(), connect.return_value)
            self.assertEqual(connect.call_args.args[0], "unix:path=/run/user/1000/bus")


class JsBridgeTest(unittest.TestCase):
    """Real GJS object and GLib variants on pipes, with only the desktop simulated."""

    def start_bridge(self, mode):
        source = (Path(__file__).resolve().parents[1] / "extension/bridge.js").read_text()
        body = "\n".join(line for line in source.splitlines() if "resource:///" not in line)
        # Never use the actual session bus or a Shell workspace.
        body = body.replace("Gio.DBus.session", "bus")
        harness = """
import GioUnix from 'gi://GioUnix';
const _ = text => text;
const Main = {sessionMode: {currentMode: 'user'}, screenShield: {
    locked: ARGV[0] === 'locked', active: false, _loginSession: {Active: ARGV[0] !== 'inactive'},
}};
Main.extensionManager = {lookup: uuid => {
    if (uuid !== 'o-tiling@oliwebd.github.com') throw Error('unknown extension');
    return ARGV[0] === 'absent' ? null : {state: 1};
}};
let active = 0;
const signals = new Map();
const common = {skip_taskbar: false, is_on_all_workspaces: () => true};
const hidden = {skip_taskbar: true, is_on_all_workspaces: () => false};
const own = minimized => ({minimized, skip_taskbar: false, is_on_all_workspaces: () => false});
const spaces = [0, 1].map(i => ({
    list_windows: () => i === 0 ? [common, hidden, own(false), own(true)] : [common, hidden],
    activate: () => { active = i; signals.get('active-workspace-changed')(); },
}));
const global = {get_current_time: () => 123, workspace_manager: {
    n_workspaces: 2, get_active_workspace: () => spaces[active],
    get_workspace_by_index: i => spaces[i],
    connect: (id, fn) => {signals.set(id, fn); return id;},
    disconnect: id => signals.delete(id),
}};
const stream = Gio.SimpleIOStream.new(GioUnix.InputStream.new(0, false),
    GioUnix.OutputStream.new(1, false));
const bus = Gio.DBusConnection.new_sync(stream, null,
    Gio.DBusConnectionFlags.DELAY_MESSAGE_PROCESSING, null, null);
const bridge = new WorkspaceBridge({get_boolean: key =>
    key === 'share' ? ARGV[0] !== 'private' : ARGV[0] === 'control'});
if (ARGV[0] !== 'starting')
    bridge.windowStatus = () => ARGV[0] === 'private';
bridge.hasWindow = app => app === 'demo.desktop';
bridge.onInput = (peer, pin) => peer === 'pc' && pin === 'f'.repeat(64) ? 'STARTING' : 'INVALID';
bridge.onDisplay = (peer, address) => peer === 'pc' && address === '10.2.3.4' ? 'WAITING' : 'INVALID';
bus.start_message_processing();
new GLib.MainLoop(null, false).run();
"""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        script = Path(directory.name) / "bridge.js"
        script.write_text(body + harness)
        proc = subprocess.Popen(["gjs", "-m", script, mode], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,
                                env=dict(os.environ, DBUS_SESSION_BUS_ADDRESS="disabled:"))
        self.addCleanup(proc.__exit__, None, None, None)
        self.addCleanup(proc.kill)
        stream = Gio.SimpleIOStream.new(
            GioUnix.InputStream.new(proc.stdout.fileno(), False),
            GioUnix.OutputStream.new(proc.stdin.fileno(), False))
        conn = Gio.DBusConnection.new_sync(stream, None, Gio.DBusConnectionFlags.NONE,
                                           None, None)
        self.addCleanup(conn.close_sync, None)
        self.enterContext(patch.object(backend, "_session_bus", return_value=conn))

    def runtime_call(self):
        return backend._session_bus().call_sync(
            'org.gnome.Shell', '/org/example/DistributedDesktops1/Bridge',
            'org.example.DistributedDesktops1.Bridge1', 'Runtime', None,
            GLib.VariantType.new('(sub)'), Gio.DBusCallFlags.NO_AUTO_START, 2500, None).unpack()

    def test_window_presence_requires_sharing_and_active_session(self):
        from dd.window_share import existing
        for mode in ("private", "locked", "inactive", "control"):
            self.start_bridge(mode)
            self.assertEqual(existing("demo.desktop", backend._session_bus), mode == "control")
            self.assertFalse(existing("unknown.desktop", backend._session_bus))

    def test_runtime_matches_release_without_sharing(self):
        self.start_bridge("private")
        self.assertEqual(self.runtime_call(), (__version__, 1, True))

    def test_runtime_reports_actual_delegation(self):
        self.start_bridge("control")
        self.assertEqual(self.runtime_call()[1:], (1, False))
        self.start_bridge("absent")
        self.assertEqual(self.runtime_call()[1:], (99, False))

    def test_runtime_not_yet_initialized(self):
        self.start_bridge("starting")
        with self.assertRaisesRegex(GLib.Error, "BRIDGE_ERROR"):
            self.runtime_call()

    def display_call(self):
        from dd import display_link
        with patch.dict(os.environ, DD_PEER_ID="pc", SSH_CONNECTION="10.2.3.4 3456 10.2.3.5 22"), \
                patch("dd.core.peer_permissions", return_value=["workspaces.list"]):
            return display_link.receive()

    def test_display_consent_bridge(self):
        self.start_bridge("control")
        self.assertEqual(self.display_call(), {"state": "WAITING"})

    def test_paired_input_requires_active_session(self):
        from dd.input_share import request_receiver
        for mode in ('locked', 'inactive', 'control'):
            self.start_bridge(mode)
            self.assertEqual(request_receiver('pc', 'f' * 64), 'STARTING' if mode == 'control' else 'SESSION_LOCKED')
        self.assertEqual(request_receiver('pc', 'invalid'), 'DENIED')

    def test_display_locked(self):
        self.start_bridge("locked")
        with self.assertRaisesRegex(ValueError, "SESSION_LOCKED"):
            self.display_call()

    def test_round_trip(self):
        self.start_bridge("control")
        query = {"op": "workspaces.list"}
        result = backend._bridge(query)
        # Count minimized windows, but never count a sticky or skipped window
        # as occupying the trailing desktop.
        self.assertEqual([row["windows"] for row in result["workspaces"]], [2, 0])
        target = result["workspaces"][1]["id"]
        change = dict(op="workspace.activate", session=result["session"], workspace=target,
                      revision=result["revision"])
        self.assertEqual(backend._bridge(change), {"active": target})
        self.assertTrue(backend._bridge(query)["workspaces"][1]["active"])
        with self.assertRaisesRegex(ValueError, "^STALE_WORKSPACE$"):
            backend._bridge(change)

    def test_guard(self):
        for mode, error in [("private", "DENIED"), ("locked", "SESSION_LOCKED"),
                            ("inactive", "SESSION_LOCKED")]:
            with self.subTest(mode=mode):
                self.start_bridge(mode)
                with self.assertRaisesRegex(ValueError, "^" + error + "$"):
                    backend._bridge({"op": "workspaces.list"})
