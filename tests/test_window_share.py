"""No desktop access. Exercise the portal contract, one-use tickets and Waypipe argv."""
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from gi.repository import GLib

from dd import backend, core, window_share as share


class PortalTests(unittest.TestCase):
    def test_only_one_window(self):
        for streams in [None, [], [(1, {})], [(1, {"source_type": 1})],
                        [(1, {"source_type": 2})] * 2, [(1, {"source_type": 4})],
                        [(0, {"source_type": 2})], [(1, {"source_type": 2, "pipewire-serial": 0})]]:
            with self.subTest(streams=streams), self.assertRaises(ValueError):
                share.stream_target(streams)
        self.assertEqual(share.stream_target([(4, {"source_type": 2})]), ("path", "4"))
        self.assertEqual(share.stream_target([(4, {"source_type": 2, "pipewire-serial": 123})]),
                         ("target-object", "123"))

    def test_consent_and_closure(self):
        bus = Mock()
        bus.get_unique_name.return_value = ":1.44"
        portal = share.WindowPortal(bus)
        session = "/org/freedesktop/portal/desktop/session/1_44/demo"
        requests = []

        def call(_name, _root, _iface, method, args, *_):
            if method == "Close":
                return
            requests.append(method)
            options = args.unpack()[-1]
            path = share.ROOT + "/request/1_44/" + options["handle_token"]
            subscribe = bus.signal_subscribe.call_args.args
            self.assertEqual(subscribe[3], path)
            result = {}
            if method == "CreateSession":
                result["session_handle"] = GLib.Variant("s", session)
            elif method == "SelectSources":
                self.assertEqual(options["types"], 2)
                self.assertFalse(options["multiple"])
            else:
                result["streams"] = GLib.Variant("a(ua{sv})", [(31, {"source_type": GLib.Variant("u", 2)})])
            GLib.idle_add(subscribe[-1], GLib.Variant("(ua{sv})", (0, result)))
            return GLib.Variant("(o)", (path,))

        bus.call_sync.side_effect = call
        fds = Mock()
        fds.get.return_value = 101
        bus.call_with_unix_fd_list_sync.return_value = (GLib.Variant("(h)", (0,)), fds)
        self.assertEqual(portal.open(), (("path", "31"), 101))
        self.assertEqual(requests, ["CreateSession", "SelectSources", "Start"])
        portal.close()
        self.assertEqual(bus.call_sync.call_args.args[3], "Close")
        self.assertEqual(bus.signal_unsubscribe.call_count, 4)

    def test_user_refusal_stops_before_pipewire(self):
        bus = Mock()
        bus.get_unique_name.return_value = ":1.20"
        portal = share.WindowPortal(bus)

        def deny(*_):
            sub = bus.signal_subscribe.call_args.args
            sub[-1](GLib.Variant("(ua{sv})", (1, {})))
            return GLib.Variant("(o)", (sub[3],))

        bus.call_sync.side_effect = deny
        with self.assertRaisesRegex(ValueError, "SHARE_CANCELLED"):
            portal.open()
        bus.call_with_unix_fd_list_sync.assert_not_called()
        bus.signal_unsubscribe.assert_called_once()


class ShareLaunch(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, DD_PEER_ID="pc", XDG_RUNTIME_DIR=temp,
                                    XDG_CONFIG_HOME=temp, DD_SIMULATE="0", WAYLAND_DISPLAY="waypipe-test"))
        core.save_config(dict(schema=1, hosts={}, peer_permissions={"pc": ["app.prepare", "workspaces.list"]}))
        self.q = dict(v=1, id="one", op="app.prepare", app="steam.desktop", profile="auto",
                      window_request="prefer")
        self.enterContext(patch.object(core, "catalog", return_value=[{"id": "steam.desktop"},
                                                                     {"id": "editor.desktop"}]))
        self.enterContext(patch("dd.game.video_available", return_value=True))

    def test_running_steam_is_not_relaunched(self):
        with (patch("dd.steam_launch.running", return_value=True),
              patch("dd.backend._session_bus", return_value="test"),
              patch("dd.window_share.run", return_value=0) as mirror,
              patch("dd.backend.sp.call") as spawn, patch("dd.steam_launch.request_exit") as stop):
            result = backend._dispatch(self.q)
            self.assertTrue(result["window_share"])
            self.assertEqual(backend.redeem(result["ticket"]), 0)
            mirror.assert_called_once_with("test", fullscreen=False)
            stop.assert_not_called()
            spawn.assert_not_called()
            with self.assertRaisesRegex(ValueError, "DENIED"):
                backend.redeem(result["ticket"])

    def test_regular_window_and_explicit_choice(self):
        for mode in ("prefer", "only"):
            with patch("dd.window_share.existing", return_value=True) as existing:
                result = backend._dispatch(dict(self.q, app="editor.desktop", window_request=mode, id=mode))
                self.assertTrue(result["window_share"])
                self.assertEqual(existing.call_count, int(mode == "prefer"))
        with self.assertRaisesRegex(ValueError, "APP_NOT_FOUND"):
            backend._dispatch(dict(self.q, app="unknown.desktop"))

    def test_no_restart_or_permission_bypass(self):
        for extra in (dict(restart_steam=True), dict(game_mode="game-1080p"), dict(window_request=True)):
            with self.assertRaises(ValueError):
                core.validate(dict(self.q, **extra))
        with patch.object(core, "hosts", return_value={"pc": {"permissions": ["app.prepare"]}}):
            with self.assertRaisesRegex(ValueError, "DENIED"):
                backend.call("pc", self.q)

    def test_waypipe_does_not_launch_an_x11_server_for_viewer(self):
        host = {"permissions": ["app.prepare", "view.open"]}
        reply = dict(ticket="a" * 64, window_share=True, game_video=True)
        with (patch.object(core, "hosts", return_value={"pc": host}),
              patch.object(backend, "_ssh", return_value=["pc"]),
              patch.object(backend, "_exchange", AsyncMock(return_value=reply)) as exchange,
              patch("dd.game_isolation.available", return_value=True),
              patch.object(backend, "_start_waypipe") as start):
            for mode in (False, "app"):
                result = backend.call("pc", dict(self.q, window_request="only"), isolated=mode)
                self.assertEqual(result["state"], "WINDOW_REQUESTED")
                self.assertEqual(exchange.await_args.args[1]["window_fullscreen"], bool(mode))
                self.assertNotIn("--xwls", start.call_args.args[0])
                self.assertEqual(start.call_args.kwargs.get("isolated", False), mode)
            reply.pop("window_share")
            with self.assertRaisesRegex(ValueError, "PEER_UPGRADE_REQUIRED"):
                backend.call("pc", dict(self.q, window_request="only"))
            self.assertEqual(start.call_count, 2)
