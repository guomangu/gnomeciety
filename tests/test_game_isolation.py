"""One-output launch protocol, without starting a compositor or contacting Steam."""
from contextlib import redirect_stderr
import io
import json
import os
import shlex
import subprocess
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, core, game_isolation, waypipe_sessions


VIDEO = "--video=h264,bpf=1000000"
HUD_ENV = {"MANGOHUD": "1", "MANGOHUD_NEXT": "1", "MANGOHUD_CONFIG": "fps_limit=45",
           "MANGOHUD_CONFIGFILE": "/fixture/hud.conf", "MANGOHUD_PRESETSFILE": "/fixture/presets"}
LAYERS = {"LD_PRELOAD": "/opt/libMangoHud.so:libkeep.so libMangoHud_dlsym.so",
          "VK_INSTANCE_LAYERS": "VK_LAYER_MANGOHUD_overlay:VK_LAYER_other"}


class IsolatedLaunch(unittest.TestCase):
    def assert_isolated_command(self, *, xwls):
        args = self.start.call_args.args[0]
        route = ["waypipe", VIDEO] + (["--xwls"] if xwls else []) + ["ssh", "acer"]
        self.assertEqual(args[:len(route)], route)
        self.assertEqual(args[-3:], ["distributed-desktops", "redeem", self.reply["ticket"]])
        prefix = args[len(route):-3]
        self.assertEqual(prefix, ["env", *(word for key in HUD_ENV for word in ("-u", key)),
                                  "DISABLE_MANGOHUD=1"])

    def setUp(self):
        self.request = dict(op="app.prepare", v=1, id="isolated", app="Borderlands 2.desktop",
                            profile="auto", game_mode="game-1080p", without_mangohud=True)
        self.reply = dict(ticket="a" * 64, plain_supported=True, game_mode="game-1080p",
                          game_video=True, use_xwls=True)
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY="wayland-test"))
        self.enterContext(patch.object(core, "hosts", return_value={"acer": {"permissions": ["app.prepare"]}}))
        self.enterContext(patch.object(backend, "_ssh", return_value=["acer"]))
        self.enterContext(patch("shutil.which", side_effect=lambda tool: "/usr/bin/" + tool))
        self.enterContext(patch.object(backend.game, "preferences", return_value=60))
        self.enterContext(patch.object(backend.game, "video_available", return_value=True))
        self.available = self.enterContext(patch.object(game_isolation, "available", return_value=True))
        self.exchange = self.enterContext(patch.object(backend, "_exchange", AsyncMock(return_value=self.reply)))
        self.start = self.enterContext(patch.object(backend, "_start_waypipe"))
        self.direct = self.enterContext(patch.object(backend, "_start"))

    def test_isolated_app_has_no_game_flags(self):
        for app, xwls in (("org.gnome.Calculator.desktop", False),
                          ("other.desktop", False), ("other.desktop", True),
                          ("steam.desktop", True), ("steam_app_123.desktop", True)):
            with self.subTest(app=app, xwls=xwls):
                req = dict(op="app.prepare", v=1, id="app1", app=app, profile="auto")
                self.exchange.return_value = dict(ticket=self.reply["ticket"], use_xwls=xwls, game_video=True)
                result = backend.call("acer", req.copy(), isolated="app")
                self.assertEqual(result["state"], "START_REQUESTED")
                sent = self.exchange.await_args.args[1].copy()
                sent.pop("allow_xwls", None)
                self.assertEqual(sent, dict(req, game_video=True))
                self.start.assert_called_once()
                self.assertEqual(self.start.call_args.kwargs["isolated"], "app")
                self.assert_isolated_command(xwls=xwls)
                self.start.reset_mock()
                self.direct.assert_not_called()

    def test_pointer_is_local_and_excludes_window_sharing(self):
        req = dict(op="app.prepare", v=1, id="fps", app="steam.desktop", profile="auto")
        mode = game_isolation.POINTER_APPLICATION
        for mirror in ("only", "prefer"):
            with self.assertRaisesRegex(ValueError, "INVALID_REQUEST"):
                backend.call("acer", dict(req, window_request=mirror), isolated=mode)
        self.exchange.assert_not_called()
        self.exchange.return_value = dict(ticket=self.reply["ticket"], game_video=True, use_xwls=True)
        backend.call("acer", req.copy(), isolated=mode)
        sent = self.exchange.await_args.args[1].copy()
        sent.pop("allow_xwls", None)
        self.assertEqual(sent, dict(req, game_video=True))
        self.assertEqual(self.start.call_args.kwargs["isolated"], mode)
        self.assert_isolated_command(xwls=True)
        self.start.reset_mock()
        self.exchange.return_value["window_share"] = True
        with self.assertRaisesRegex(ValueError, "INVALID_MESSAGE"):
            backend.call("acer", req.copy(), isolated=mode)
        self.start.assert_not_called()

    def test_isolated_app_rejects_missing_kwin_and_game_flags(self):
        with self.assertRaisesRegex(ValueError, "INVALID_REQUEST"):
            backend.call("acer", self.request, isolated="app")
        self.available.return_value = False
        req = dict(op="app.prepare", v=1, id="app1", app="other.desktop", profile="auto")
        with self.assertRaisesRegex(ValueError, "BACKEND_MISSING"):
            backend.call("acer", req, isolated="app")
        self.exchange.assert_not_called()
        self.start.assert_not_called()
        self.direct.assert_not_called()

    def test_isolated_marker_requires_strict_profile(self):
        req = dict(self.request, allow_xwls=True, isolated_game=True)
        self.assertEqual(core.validate(req), req)
        for values in (dict(isolated_game=1), dict(isolated_game="true"),
                       dict(allow_xwls=False), dict(allow_xwls=1),
                       dict(game_mode="game-720p"), dict(without_mangohud=False),
                       dict(restart_steam=True)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                core.validate(dict(req, **values))
        with self.assertRaises(ValueError):
            backend.call("acer", req)
        self.exchange.assert_not_called()

    def test_isolation_keeps_h264_with_legacy_reply(self):
        result = backend.call("acer", self.request, isolated=True)
        self.assertEqual(result["state"], "START_REQUESTED")
        sent = self.exchange.await_args.args[1]
        self.assertEqual(sent["game_mode"], "game-1080p")
        self.assertIs(sent["without_mangohud"], True)
        self.assertIs(sent["game_video"], True)
        # The local launcher sets a dedicated ticket flag. A 0.12.8 peer
        # simply ignores it and does not echo it in its response.
        self.assertIs(sent["isolated_game"], True)
        self.assertNotIn("isolated_game", self.reply)
        self.assertNotIn("isolated", sent)
        self.assertNotIn("restart_steam", sent)
        self.start.assert_called_once()
        self.assertIs(self.start.call_args.kwargs["isolated"], True)
        self.assertIsNotNone(self.start.call_args.kwargs["slot"])
        self.assert_isolated_command(xwls=True)

    def test_remote_compatibility_environment_for_old_and_new_hosts(self):
        backend.call("acer", self.request, isolated=True)
        args = self.start.call_args.args[0]
        self.assert_isolated_command(xwls=True)
        # Exercise the actual prefix as it runs before the peer redeems a ticket.
        output = subprocess.check_output([*args[args.index("env"):-3], sys.executable, "-I", "-c",
            "import os,json; print(json.dumps(dict(os.environ)))"], env=dict(HUD_ENV, KEEP="value"))
        env = json.loads(output)
        self.assertEqual(env["KEEP"], "value")
        self.assertEqual(env["DISABLE_MANGOHUD"], "1")
        self.assertFalse(HUD_ENV.keys() & env.keys())
        for app in ("editor.desktop", "steam.desktop", "steam_app_123.desktop"):
            with self.subTest(app=app):
                inherited = dict(env, **LAYERS)
                request = dict(app=app, game_fps=60)
                self.assertEqual(backend.game.limit(request, ["app"], inherited), ["app"])
                self.assertEqual(inherited["LD_PRELOAD"], "libkeep.so")
                self.assertEqual(inherited["VK_INSTANCE_LAYERS"], "VK_LAYER_other")

    def test_log_distinguishes_routes_without_disclosing_request(self):
        for isolated, mode in ((True, "isolated"), (False, "direct")):
            with self.subTest(mode=mode):
                log = io.StringIO()
                with redirect_stderr(log):
                    backend.call("acer", self.request, isolated=isolated)
                self.assertEqual(log.getvalue().strip(), f"Waypipe game fps=60 video=h264 mode={mode}")

    def test_non_game_video_on_legacy_peer_and_explicit_refusal(self):
        req = dict(op="app.prepare", v=1, id="video1", app="org.gnome.Calculator.desktop", profile="auto")
        for isolated, start in ((False, self.direct), ("app", self.start)):
            with self.subTest(isolated=isolated):
                self.exchange.return_value = dict(ticket=self.reply["ticket"], game_video=False)
                backend.call("acer", req.copy(), isolated=isolated)
                self.assertEqual(start.call_args.args[0][:3], ["waypipe", VIDEO, "ssh"])
                self.assertNotIn("game_fps", self.exchange.await_args.args[1])
                start.reset_mock()
                self.exchange.return_value["video_supported"] = False
                with self.assertRaisesRegex(ValueError, "VIDEO_UNAVAILABLE"):
                    backend.call("acer", req.copy(), isolated=isolated)
                self.direct.assert_not_called()
                self.start.assert_not_called()

    def test_no_direct_fallback_without_kwin(self):
        self.available.return_value = False
        with self.assertRaisesRegex(ValueError, "BACKEND_MISSING"):
            backend.call("acer", self.request, isolated=True)
        self.exchange.assert_not_called()
        self.direct.assert_not_called()
        self.start.assert_not_called()
        self.assertEqual(waypipe_sessions.list_sessions("acer"), [])

    def test_no_fallback_without_xwayland_or_mode_acknowledgement(self):
        for key, error in (("use_xwls", "GAME_XWAYLAND_MISSING"),
                           ("game_mode", "STEAM_UPDATE_REQUIRED"),
                           ("plain_supported", "STEAM_UPDATE_REQUIRED")):
            with self.subTest(key=key):
                self.exchange.return_value = {k: v for k, v in self.reply.items() if k != key}
                with self.assertRaisesRegex(ValueError, error):
                    backend.call("acer", self.request, isolated=True)
                self.direct.assert_not_called()
                self.start.assert_not_called()

    def test_direct_profile_keeps_negotiated_video(self):
        self.available.return_value = False
        backend.call("acer", self.request)
        self.direct.assert_called_once()
        args = self.direct.call_args.args[0]
        self.assertEqual(args[:3], ["waypipe", "--video=h264,bpf=1000000", "--xwls"])
        self.assertIs(self.exchange.await_args.args[1]["game_video"], True)
        self.assertNotIn("isolated_game", self.exchange.await_args.args[1])
        self.assertNotIn("DISABLE_MANGOHUD=1", args)

    def test_isolated_is_not_a_remote_mode(self):
        with self.assertRaisesRegex(ValueError, "INVALID_REQUEST"):
            core.validate(dict(self.request, game_mode="game-isolated"))


class IsolationTransport(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(game_isolation, "available", return_value=True))
        self.env = {"WAYLAND_DISPLAY": "wayland-test", "DISPLAY": ":17",
                    "WAYLAND_SOCKET": "31", "SESSION_MANAGER": "outer-session"}
        self.args = ["waypipe", VIDEO, "--xwls", "ssh", "path with spaces and 'quotes'; $HOME", "acer",
                     "distributed-desktops", "redeem", "a" * 64]

    def test_isolated_native_app_cannot_trigger_game_capture(self):
        args = ["waypipe", VIDEO, *self.args[3:]]
        child = Mock(pid=123, stderr=io.BytesIO())
        slot = Mock()
        slot.wait.return_value = 0
        with (patch.dict(os.environ, self.env), patch.object(backend.sp, "Popen", return_value=child) as start,
              patch.object(game_isolation, "channel"), patch.object(game_isolation, "deliver") as deliver):
            backend._start_waypipe(args, slot=slot, isolated="app")
        slot.attach.assert_called_once_with(child, isolated="app")
        cmd = start.call_args.args[0]
        self.assertEqual(cmd[:3], ["dbus-run-session", "--", "/usr/bin/kwin_wayland"])
        self.assertEqual(cmd[cmd.index("--output-count") + 1], "1")
        self.assertTrue(cmd[cmd.index("--socket") + 1].startswith("dd-app-"))
        self.assertFalse({"--width", "--height", "--scale"}.intersection(cmd))
        self.assertNotIn(args[-1], repr(cmd))
        self.assertEqual(deliver.call_args.args[1:], (child.pid, args))
        self.assertIs(deliver.call_args.kwargs["attest"], slot.attest_helper)

    def test_game_keeps_distinct_attestation_scope(self):
        child = Mock(pid=123, stderr=io.BytesIO())
        slot = Mock()
        slot.wait.return_value = 0
        with (patch.dict(os.environ, self.env), patch.object(backend.sp, "Popen", return_value=child),
              patch.object(game_isolation, "channel"), patch.object(game_isolation, "deliver") as deliver):
            backend._start_waypipe(self.args, slot=slot, isolated=True)
        slot.attach.assert_called_once_with(child, isolated=True)
        self.assertIs(deliver.call_args.kwargs["attest"], slot.attest_helper)

    def test_compatibility_uses_fullscreen_without_inherited_hud(self):
        for application in (True, False):
            with self.subTest(application=application):
                env = dict(self.env, **HUD_ENV, **LAYERS)
                cmd = game_isolation.command(self.args, env, application=application)
                self.assertEqual(cmd[cmd.index("--fullscreen") + 1], "true")
                self.assertFalse(HUD_ENV.keys() & env.keys())
                self.assertEqual(env["LD_PRELOAD"], "libkeep.so")
                self.assertEqual(env["VK_INSTANCE_LAYERS"], "VK_LAYER_other")
                self.assertEqual(env["DISABLE_MANGOHUD"], "1")

    def test_kwin_title_language_is_predictable(self):
        self.env.update(LC_ALL="fr_FR.UTF-8", LANGUAGE="fr")
        game_isolation.command(self.args, self.env)
        self.assertEqual(self.env["LC_ALL"], "C")
        self.assertEqual(self.env["LANGUAGE"], "C")

    def test_one_output_and_no_ticket_in_launcher(self):
        cmd = game_isolation.command(self.args, self.env)
        self.assertEqual(cmd[:3], ["dbus-run-session", "--", "/usr/bin/kwin_wayland"])
        self.assertFalse({"--width", "--height", "--scale"}.intersection(cmd))
        for option, value in (("--output-count", "1"), ("--fullscreen", "true"),
                              ("--wayland-display", "wayland-test")):
            self.assertEqual(cmd[cmd.index(option) + 1], value)
        for flag in ("--no-global-shortcuts", "--no-kactivities", "--no-lockscreen"):
            self.assertIn(flag, cmd)
        for arg in (self.args[4], self.args[-1]):
            self.assertNotIn(arg, repr((cmd, self.env)))
        for inherited in ("DISPLAY", "WAYLAND_SOCKET", "SESSION_MANAGER"):
            self.assertNotIn(inherited, self.env)
        second = game_isolation.command(self.args, dict(self.env))
        self.assertNotEqual(cmd[cmd.index("--socket") + 1], second[second.index("--socket") + 1])

    def test_argv_round_trip_only_to_private_session(self):
        # Run the real helper with execvp replaced by an argv recorder. The peer
        # PID/UID, process group, session and socket checks remain real.
        self.check_round_trip(self.args, application=False)

    def test_native_app_argv_round_trip_only_to_private_session(self):
        self.check_round_trip(["waypipe", VIDEO, *self.args[3:]], application=True)

    def check_round_trip(self, args, *, application):
        self.env["LANGUAGE"] = "fr"
        cmd = game_isolation.command(args, self.env, application=application)
        self.env["WAYLAND_DISPLAY"] = cmd[cmd.index("--socket") + 1]
        helper = shlex.split(cmd[cmd.index("--exit-with-session") + 1])
        script = """
from contextlib import redirect_stderr
import io
import json, os, runpy, sys
os.execvp = lambda binary, args: print(json.dumps([binary, args, os.environ.get("LANGUAGE")]))
runpy.run_path(sys.argv[1], run_name="__main__")
"""
        for own in (True, False):
            with self.subTest(own=own), game_isolation.channel(self.env) as server:
                server.settimeout(3)
                with subprocess.Popen([sys.executable, "-I", "-B", "-c", script, helper[-1]],
                                      env=self.env, start_new_session=True, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) as peer:
                    attest = Mock()
                    if own:
                        game_isolation.deliver(server, peer.pid, args, attest=attest)
                        attest.assert_called_once_with(peer.pid)
                    else:
                        with self.assertRaisesRegex(ValueError, "WAYPIPE_START_FAILED"):
                            game_isolation.deliver(server, os.getsid(0), args, attest=attest)
                        attest.assert_not_called()
                    output, errors = peer.communicate(timeout=4)
                    self.assertNotIn(args[-1], errors)
                    if own:
                        self.assertEqual(peer.returncode, 0, errors)
                        self.assertEqual(json.loads(output), ["waypipe", args, "fr"])
                    else:
                        self.assertNotEqual(peer.returncode, 0)
                        self.assertFalse(output)

    def test_reject_missing_or_invalid_video_and_missing_game_xwls(self):
        for args in (["waypipe", VIDEO, "ssh"], ["waypipe", "--xwls", "ssh"],
                     ["waypipe", "--video=h264", "--xwls", "ssh"],
                     ["waypipe", VIDEO + "0", "--xwls", "ssh"]):
            with self.assertRaisesRegex(ValueError, "GAME_XWAYLAND_MISSING"):
                game_isolation.command(args, self.env)

    def test_delivery_timeout_stops_dedicated_session(self):
        popen = subprocess.Popen

        def stand_in(cmd, **kwargs):
            self.assertEqual(cmd[0], "dbus-run-session")
            self.assertTrue(kwargs["start_new_session"])
            self.assertFalse(kwargs.get("shell"))
            return popen([sys.executable, "-I", "-c", "import time; time.sleep(5)"], **kwargs)

        with (patch.dict(os.environ, self.env),
              patch.object(backend.sp, "Popen", side_effect=stand_in),
              patch.object(game_isolation, "deliver", side_effect=TimeoutError),
              patch.object(waypipe_sessions, "_GRACE", 0.05),
              waypipe_sessions.reserve("test-dell", "Borderlands 2.desktop") as slot):
            try:
                with self.assertRaisesRegex(ValueError, "WAYPIPE_START_FAILED"):
                    backend._start_waypipe(self.args, slot=slot, isolated=True)
                self.assertIsNotNone(slot.child.returncode)
                self.assertEqual(waypipe_sessions.list_sessions("test-dell"), [])
            finally:
                if slot.child is not None and slot.child.poll() is None:
                    slot.child.kill()
                    slot.child.wait()
