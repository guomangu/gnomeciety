"""Physical output and process boundaries for the X11 compatibility guard."""
from pathlib import Path
import tempfile
import unittest

from unittest.mock import Mock, patch

from dd import game_geometry


class GeometryPolicy(unittest.TestCase):
    output = (3840, 2400)
    frame = (42, 123, 12000, 6750)

    def setUp(self):
        self.guard = game_geometry.Guard()

    def sample(self, output, frame, start=0):
        self.assertIsNone(self.guard.observe(output, frame, start))
        self.assertIsNone(self.guard.observe(output, frame, start + 0.3))
        return self.guard.observe(output, frame, start + 0.6)

    def test_only_complete_single_current_mode_is_used(self):
        tracker = game_geometry.Outputs.__new__(game_geometry.Outputs)
        tracker.outputs = {5: 12}
        tracker.pending, tracker.modes = {}, {}
        tracker.mode(None, 12, 2, 12000, 6750, 60000)
        tracker.done(None, 12)
        self.assertIsNone(tracker.size())
        tracker.mode(None, 12, 3, 3840, 2400, 60000)
        self.assertIsNone(tracker.size())
        tracker.done(None, 12)
        self.assertEqual(tracker.size(), self.output)
        tracker.mode(None, 12, 1, 1920, 1080, 60000)
        self.assertIsNone(tracker.size())
        tracker.done(None, 12)
        self.assertEqual(tracker.size(), (1920, 1080))
        tracker.outputs[7] = 13
        self.assertIsNone(tracker.size())

    def test_identity_and_active_window_rechecked_before_shrink(self):
        x11 = game_geometry.X11.__new__(game_geometry.X11)
        x11.d, x11.lib, x11.frame = 77, Mock(), Mock(return_value=self.frame)
        args = (self.frame, self.output, ":2", "wayland-abc")
        with patch.object(game_geometry, "game_process", return_value=False) as identity:
            x11.shrink(*args)
            identity.assert_called_once_with(123, ":2", "wayland-abc")
            identity.return_value = True
            x11.frame.return_value = (42, 456, 12000, 6750)
            x11.shrink(*args)
            x11.lib.XResizeWindow.assert_not_called()
            x11.frame.return_value = self.frame
            x11.shrink(*args)
            x11.lib.XResizeWindow.assert_called_once()
            _, xid, width, height = x11.lib.XResizeWindow.call_args.args
            self.assertEqual((xid.value, width, height), (42, *self.output))

    def test_scale_is_never_multiplied_back_into_physical_bounds(self):
        for now, size in enumerate([self.output, (1920, 1080), (1366, 768), self.output]):
            self.assertEqual(self.sample(size, self.frame, now * 4), size)

    def test_never_grow_a_smaller_dimension(self):
        for width, height, expected in [(1280, 720, None), (1536, 960, None), (3840, 2400, None),
                                        (12000, 720, (3840, 720)), (1280, 6750, (1280, 2400))]:
            with self.subTest(width=width, height=height):
                self.guard = game_geometry.Guard()
                self.assertEqual(self.sample(self.output, (42, 123, width, height)), expected)

    def test_unstable_window_or_monitor_never_triggers(self):
        for i, (size, frame) in enumerate([
            (self.output, self.frame), (self.output, self.frame),
            ((1920, 1080), self.frame), (self.output, self.frame),
            (self.output, (42, 457, 12000, 6750)), (self.output, None),
            (None, self.frame), (self.output, self.frame),
            (self.output, (49, 123, 12000, 6750)), (self.output, (49, 123, 4800, 2700)),
        ]):
            self.assertIsNone(self.guard.observe(size, frame, i * 0.35))

    def test_bounded_retries_despite_focus_loss(self):
        corrections = [i for i in range(40)
                       if self.guard.observe(self.output, self.frame, i * 0.3)]
        self.assertEqual(len(corrections), 2)
        self.assertGreaterEqual((corrections[1] - corrections[0]) * 0.3, 2.0)
        self.assertIsNone(self.guard.observe(self.output, None, 12))
        self.assertIsNone(self.sample(self.output, self.frame, 15))
        self.assertEqual(self.sample((1920, 1080), self.frame, 18), (1920, 1080))


class GameIdentity(unittest.TestCase):
    def test_reject_non_game_or_non_fullscreen_before_geometry_query(self):
        x11 = game_geometry.X11.__new__(game_geometry.X11)
        x11.root = 1
        x11.lib = Mock()
        x11.atoms = {"_NET_WM_STATE_FULLSCREEN": 5}
        game = b"steam_app_49520\0steam_app_49520\0"
        for props in [[()], [(10,), b"steam\0Steam\0"],
                      [(10,), game, (4,)], [(10,), game, (5,), ()]]:
            with self.subTest(props=props):
                x11.prop = Mock(side_effect=props)
                self.assertIsNone(x11.frame())
        x11.lib.XGetGeometry.assert_not_called()

    def test_local_displays_only(self):
        for display in (":2", ":2.0"):
            self.assertTrue(game_geometry.valid_displays(display, "wayland-abcdef"))
        for pair in [("host:2", "wayland-0"), (":2", ""), (":2", "../wayland-0"),
                     ("", "wayland-0"), (":2", "/tmp/wayland-0")]:
            with self.subTest(pair=pair):
                self.assertFalse(game_geometry.valid_displays(*pair))

    def test_game_must_match_both_displays_and_steam_id(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        proc = root / "123"
        proc.mkdir()
        (proc / "comm").write_text("Borderlands2.ex\n")
        env = b"SteamAppId=49520\0DISPLAY=:2\0WAYLAND_DISPLAY=wayland-abc\0"
        (proc / "environ").write_bytes(env)

        def valid(pid=123):
            return game_geometry.game_process(pid, ":2", "wayland-abc", root=root)

        self.assertTrue(valid())
        self.assertFalse(valid(456))
        for before, after in [(b"49520", b"495200"), (b":2", b":20"),
                              (b"wayland-abc", b"wayland-abcd"), (b"SteamAppId", b"OTHER")]:
            with self.subTest(before=before):
                (proc / "environ").write_bytes(env.replace(before, after))
                self.assertFalse(valid())
        (proc / "environ").write_bytes(env.replace(b"SteamAppId", b"SteamGameId"))
        self.assertTrue(valid())
        for name in ("steam", "Launcher.exe", "Borderlands2.ex2"):
            (proc / "comm").write_text(name + "\n")
            self.assertFalse(valid())
