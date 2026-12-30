"""Steam catalog entry and one-use ticket, without a real game or a display."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, mock_open, patch

from dd import backend, core, steam_launch


class SteamShortcut(unittest.TestCase):
    argv = ["/usr/bin/steam", "steam://rungameid/49520"]

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=root, XDG_CONFIG_HOME=root,
                                    XDG_RUNTIME_DIR=root, DD_PEER_ID="pc", DD_SIMULATE="0",
                                    DISPLAY=":12", WAYLAND_DISPLAY="waypipe-demo",
                                    DBUS_SESSION_BUS_ADDRESS="unix:path=/test-bus"))
        core.save_config({"schema": 1, "hosts": {}, "peer_permissions": {"pc": ["app.prepare"]}})
        self.q = dict(v=1, op="app.prepare", app="Borderlands 2.desktop", profile="auto",
                      id="game1", allow_xwls=True)
        self.enterContext(patch.object(core, "catalog", return_value=[
            {"id": self.q["app"], "name": "Borderlands 2"}]))
        self.resolve = self.enterContext(patch("dd.catalog_launch.resolve", return_value=(self.argv, None)))
        self.games = self.enterContext(patch("dd.steam_probe.probe", return_value={
            "game-executable": False, "game-session": False}))
        self.busy = self.enterContext(patch("dd.steam_launch.running", return_value=False))
        self.enterContext(patch("shutil.which", return_value="/usr/bin/test"))
        self.run = self.enterContext(patch("subprocess.call", return_value=0))

    def test_catalog_ticket_uses_steam_environment(self):
        self.assertTrue(steam_launch.shortcut_present())
        response = backend._dispatch(self.q)
        self.assertTrue(response["use_xwls"])
        backend.redeem(response["ticket"])
        self.assertEqual(self.run.call_args.args[0], ["steam", "-applaunch", "49520", "-NoLauncher", "-Windowed", "-ResX=1280", "-ResY=720"])
        env = self.run.call_args.kwargs["env"]
        self.assertEqual(env["DISPLAY"], ":12")
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/test-bus")
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend.redeem(response["ticket"])

    def test_steam_busy_or_satellite_missing(self):
        with self.assertRaisesRegex(ValueError, "GAME_XWAYLAND_MISSING"):
            backend._dispatch(dict(self.q, id="other", allow_xwls=False))
        self.busy.return_value = True
        with self.assertRaisesRegex(ValueError, "APP_ALREADY_RUNNING"):
            backend._dispatch(self.q)
        self.run.assert_not_called()

    def test_recheck_at_redemption(self):
        ticket = backend._dispatch(self.q)["ticket"]
        self.resolve.return_value = (["steam", "steam://rungameid/1"], None)
        with self.assertRaisesRegex(ValueError, "PROFILE_CHANGED"):
            backend.redeem(ticket)
        self.run.assert_not_called()

    def test_exact_local_command(self):
        self.assertTrue(steam_launch.borderlands(["xdg-open", "steam://run/49520"]))
        for cmd in (["other", self.argv[1]], self.argv + ["extra"], ["steam", "steam://run/495200"]):
            self.assertFalse(steam_launch.borderlands(cmd))

    @patch("dd.steam_launch.subprocess.Popen")
    def test_confirmed_restart_only_on_redemption(self, spawn):
        self.busy.side_effect = [True, True, False, False]
        spawn.return_value.wait.return_value = 0
        result = backend._dispatch(dict(self.q, restart_steam=True))
        self.assertTrue(result["restart_supported"])
        spawn.assert_not_called()
        backend.redeem(result["ticket"])
        self.assertEqual(spawn.call_args.args[0], ["steam", "-shutdown"])
        self.run.assert_called_once()
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend.redeem(result["ticket"])
        spawn.assert_called_once()

    @patch("dd.steam_launch.subprocess.Popen")
    def test_refuse_new_session_and_unrelated_app(self, spawn):
        ticket = backend._dispatch(dict(self.q, restart_steam=True))["ticket"]
        self.busy.return_value = True
        with self.assertRaisesRegex(ValueError, "APP_ALREADY_RUNNING"):
            backend.redeem(ticket)
        self.resolve.return_value = (["other"], None)
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend._dispatch(dict(self.q, id="different", restart_steam=True))
        with self.assertRaises(ValueError):
            core.validate(dict(self.q, restart_steam="true"))
        spawn.assert_not_called()

    @patch("dd.steam_launch.subprocess.Popen")
    def test_timeout_does_not_force_or_launch(self, spawn):
        self.busy.return_value = True
        spawn.return_value.wait.side_effect = steam_launch.subprocess.TimeoutExpired("steam", 6)
        ticket = backend._dispatch(dict(self.q, restart_steam=True))["ticket"]
        with self.assertRaisesRegex(ValueError, "STEAM_EXIT_TIMEOUT"):
            backend.redeem(ticket)
        spawn.return_value.kill.assert_not_called()
        spawn.return_value.terminate.assert_not_called()
        self.run.assert_not_called()

    def isolated_ticket(self):
        q = dict(self.q, isolated_game=True, game_mode="game-1080p", without_mangohud=True)
        return backend._dispatch(q)["ticket"]

    def test_geometry_pipe_accepts_only_one_valid_mode(self):
        for record, expected in [(b"1080x1920\n", (1080, 1920)), (b"", None),
                                 (b"65536x768\n", None), (b"012x34\n", None),
                                 (b"1x0\n", None), (b"1x2\n3x4\n", None)]:
            read, write = os.pipe()
            with os.fdopen(read, 'rb') as stream:
                with os.fdopen(write, 'wb') as sender:
                    sender.write(record)
                self.assertEqual(backend._initial_mode(stream), expected)
        with patch("select.select", return_value=([], [], [])):
            self.assertIsNone(backend._initial_mode(None))

    def test_private_launch_follows_verified_output(self):
        ticket = self.isolated_ticket()
        with (patch.object(backend, "_waypipe_game_session", return_value=True),
              patch.object(backend, "_initial_mode", return_value=(1600, 1200)),
              patch("subprocess.Popen")):
            backend.redeem(ticket)
        self.assertEqual(self.run.call_args.args[0][-3:], ["-Fullscreen", "-ResX=1600", "-ResY=1200"])

    def test_isolated_ticket_owns_guard_only_until_game_launcher_returns(self):
        ticket = self.isolated_ticket()
        with (patch.object(backend, "_waypipe_game_session", return_value=True),
              patch("subprocess.Popen") as spawn):
            child = spawn.return_value

            def launch(*args, **kwargs):
                spawn.assert_called_once()
                child.stdin.close.assert_not_called()
                return 7

            self.run.side_effect = launch
            self.assertEqual(backend.redeem(ticket), 7)
            argv = spawn.call_args.args[0]
            self.assertEqual(argv[:2], [sys.executable, "-I"])
            self.assertEqual(os.path.basename(argv[2]), "game_geometry.py")
            self.assertEqual(spawn.call_args.kwargs["stdin"], subprocess.PIPE)
            child.stdin.close.assert_called_once()
            child.wait.assert_called_once_with(timeout=1)
            child.terminate.assert_not_called()
            with self.assertRaisesRegex(ValueError, "DENIED"):
                backend.redeem(ticket)
            spawn.assert_called_once()

    def test_only_private_waypipe_server_authorizes_observation(self):
        for executable, args, allowed in [
            (True, b"waypipe\0--display\0waypipe-demo\0--xwls\0server\0distributed-desktops\0redeem\0", True),
            (False, b"waypipe\0--display\0waypipe-demo\0--xwls\0server\0", False),
            (True, b"waypipe\0--display\0waypipe-demo\0server\0app\0--xwls\0", False),
            (True, b"waypipe\0--display\0other\0--xwls\0server\0", False),
            (True, b"waypipe\0--xwls\0client\0", False),
        ]:
            with (self.subTest(args=args, executable=executable),
                  patch("os.path.samefile", return_value=executable),
                  patch("pathlib.Path.open", mock_open(read_data=args))):
                self.assertEqual(backend._waypipe_game_session(), allowed)

    def test_guard_never_started_on_native_desktop(self):
        ticket = self.isolated_ticket()
        with (patch.object(backend, "_waypipe_game_session", return_value=False),
              patch("subprocess.Popen") as spawn):
            backend.redeem(ticket)
            spawn.assert_not_called()

    def test_guard_timeout_stops_child_even_on_launch_failure(self):
        ticket = self.isolated_ticket()
        self.run.side_effect = OSError("test")
        with (patch.object(backend, "_waypipe_game_session", return_value=True),
              patch("subprocess.Popen") as spawn):
            child = spawn.return_value
            timeout = subprocess.TimeoutExpired("guard", 1)
            child.wait.side_effect = [timeout, timeout, 0]
            with self.assertRaises(OSError):
                backend.redeem(ticket)
            child.stdin.close.assert_called_once()
            child.terminate.assert_called_once()
            child.kill.assert_called_once()

    def test_missing_guard_does_not_block_game(self):
        ticket = self.isolated_ticket()
        with (patch.object(backend, "_waypipe_game_session", return_value=True),
              patch("subprocess.Popen", side_effect=OSError("test"))):
            self.assertEqual(backend.redeem(ticket), 0)
            self.run.assert_called_once()

    def test_plain_launch_preserves_rate_and_skips_wrapper(self):
        result = backend._dispatch(dict(self.q, game_fps=60, restart_steam=True, without_mangohud=True))
        self.assertTrue(result["plain_supported"])
        backend.redeem(result["ticket"])
        self.assertEqual(self.run.call_args.args[0][0], "steam")
        self.assertEqual(self.run.call_args.kwargs["env"]["DXVK_FRAME_RATE"], "60")
        with self.assertRaises(ValueError):
            core.validate(dict(self.q, without_mangohud="yes"))

    @patch("dd.steam_launch.subprocess.Popen")
    def test_modes_no_implicit_restart_or_overlay(self, spawn):
        self.enterContext(patch.dict(os.environ, MANGOHUD="1", MANGOHUD_CONFIG="other"))
        for mode, flags in (("game-720p", ["-Windowed", "-ResX=1280", "-ResY=720"]),
                            ("game-1080p", ["-Fullscreen", "-ResX=1920", "-ResY=1080"])):
            with self.subTest(mode=mode):
                q = dict(self.q, id=mode, game_mode=mode, without_mangohud=True, game_fps=60)
                result = backend._dispatch(q)
                self.assertEqual(result["game_mode"], mode)
                backend.redeem(result["ticket"])
                self.assertEqual(self.run.call_args.args[0], ["steam", "-applaunch", "49520", "-NoLauncher", *flags])
                env = self.run.call_args.kwargs["env"]
                self.assertNotIn("MANGOHUD", env)
                self.assertNotIn("MANGOHUD_CONFIG", env)
                self.assertEqual(env["DXVK_FRAME_RATE"], "60")
                self.busy.return_value = True
                with self.assertRaisesRegex(ValueError, "APP_ALREADY_RUNNING"):
                    backend._dispatch(dict(q, id=mode + "-busy"))
                self.busy.return_value = False
        spawn.assert_not_called()

    def test_mode_validation(self):
        q = dict(self.q, game_mode="game-1080p", without_mangohud=True)
        for override in (dict(game_mode="-custom"), dict(game_mode=None), dict(restart_steam=True),
                         dict(without_mangohud=False)):
            with self.assertRaisesRegex(ValueError, "INVALID_REQUEST"):
                core.validate(dict(q, **override))
        self.resolve.return_value = (["other"], None)
        with self.assertRaisesRegex(ValueError, "DENIED"):
            backend._dispatch(q)

    @patch("dd.steam_launch.subprocess.Popen")
    def test_guard_at_prepare_and_before_shutdown(self, spawn):
        self.busy.return_value = True
        self.games.return_value = {"game-session": True}
        with self.assertRaisesRegex(ValueError, "GAME_ALREADY_RUNNING"):
            backend._dispatch(dict(self.q, restart_steam=True))
        self.games.return_value = {"game-session": False}
        result = backend._dispatch(dict(self.q, id="race", restart_steam=True))
        self.assertTrue(result["guarded_restart"])
        self.games.return_value = {"game-executable": True}
        with self.assertRaisesRegex(ValueError, "GAME_ALREADY_RUNNING"):
            backend.redeem(result["ticket"])
        self.games.return_value = {}
        with self.assertRaisesRegex(ValueError, "STEAM_CHECK_FAILED"):
            steam_launch.request_exit()
        self.games.assert_called_with(any_app=True)
        spawn.assert_not_called()
        self.run.assert_not_called()

    def test_incompatible_peer(self):
        legacy = dict(ticket="a" * 64, restart_supported=True, plain_supported=True)
        host = {"permissions": ["app.prepare"]}
        with (patch.object(core, "hosts", return_value={"pc": host}),
              patch.object(backend, "_exchange", AsyncMock(return_value=legacy)),
              patch.object(backend, "_ssh", return_value=[]),
              patch.object(backend, "_start") as start,
              patch.object(backend.game, "video_available", return_value=True)):
            for option in (dict(game_mode="game-1080p", without_mangohud=True), dict(restart_steam=True)):
                with self.assertRaisesRegex(ValueError, "STEAM_UPDATE_REQUIRED"):
                    backend.call("pc", dict(self.q, **option))
            start.assert_not_called()
