"""Exercise the GNOME bridge contract without opening a session bus."""
import os
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib

from dd import backend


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
