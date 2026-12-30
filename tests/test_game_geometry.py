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
            x11.shrink(*args, confirmed=lambda: True)
            identity.assert_called_once_with(123, ":2", "wayland-abc")
            identity.return_value = True
            x11.frame.return_value = (42, 456, 12000, 6750)
            x11.shrink(*args, confirmed=lambda: True)
            x11.lib.XResizeWindow.assert_not_called()
            x11.frame.return_value = self.frame
            x11.shrink(*args, confirmed=lambda: True)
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
            for socket in ("wayland-abcdef", "waypipe-demo"):
                self.assertTrue(game_geometry.valid_displays(display, socket))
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


class RenderingChild(unittest.TestCase):
    output = (1920, 1080)
    parent = (42, 123, *output)
    child = (73, 123, 4800, 2700)

    def setUp(self):
        self.x = game_geometry.X11.__new__(game_geometry.X11)
        self.x.d, self.x.lib, self.x.root = 77, Mock(), 1
        self.x.frame = Mock(return_value=self.parent)
        self.x.children = Mock(return_value=(73,))
        self.x.child_geometry = Mock(return_value=(0, 0, 4800, 2700))
        self.x.prop = Mock(return_value=())
        self.identity = self.enterContext(patch.object(game_geometry, "game_process", return_value=True))

    def shrink(self):
        return self.x.shrink(self.parent, self.output, ":2", "wayland-abc", confirmed=lambda: True, child=self.child)

    def test_shrink_single_oversized_rendering_child_not_parent(self):
        self.assertEqual(self.x.oversized_child(self.parent, self.output), self.child)
        for owner in ((), (123,)):
            with self.subTest(owner=owner):
                self.x.prop.return_value = owner
                self.x.child_geometry.side_effect = [(0, 0, 4800, 2700), (0, 0, *self.output)]
                self.assertTrue(self.shrink())
                self.x.lib.XResizeWindow.assert_called_once()
                _, xid, width, height = self.x.lib.XResizeWindow.call_args.args
                self.assertEqual((xid.value, width, height), (73, 1920, 1080))
                self.x.lib.reset_mock()

    def test_lost_parentage_after_request_is_not_retried(self):
        self.x.children.side_effect = [(73,), (74,)]
        self.assertIs(self.shrink(), False)
        self.x.lib.XResizeWindow.assert_called_once()

    def test_ambiguous_or_lost_parentage(self):
        for children in [(), (73, 74), (74,)]:
            with self.subTest(children=children):
                self.x.children.return_value = children
                if len(children) != 1:
                    self.assertIsNone(self.x.oversized_child(self.parent, self.output))
                self.shrink()
                self.x.lib.XResizeWindow.assert_not_called()

    def test_reject_offset_or_small_child(self):
        for rect in [None, (1, 0, 4800, 2700), (0, -1, 4800, 2700), (0, 0, 1920, 1080),
                     (0, 0, 1280, 720), (0, 0, 4800, 720), (0, 0, 1280, 2700)]:
            with self.subTest(rect=rect):
                self.x.child_geometry.return_value = rect
                self.assertIsNone(self.x.oversized_child(self.parent, self.output))
                self.shrink()
                self.x.lib.XResizeWindow.assert_not_called()

    def test_recheck_parent_geometry_focus_and_child_owner(self):
        self.assertIsNone(self.x.oversized_child(self.parent, (1366, 768)))
        for frame in [None, (42, 123, 1536, 960), (43, 123, *self.output), (42, 456, *self.output)]:
            with self.subTest(frame=frame):
                self.x.frame.return_value = frame
                self.shrink()
        self.x.frame.return_value = self.parent
        self.x.prop.return_value = (456,)
        self.shrink()
        self.x.prop.return_value = (123,)
        self.identity.return_value = False
        self.shrink()
        self.x.lib.XResizeWindow.assert_not_called()

    old = (1366, 768)

    def observe_mode(self, size, start, count=3, *, frame=None):
        self.outputs.size.return_value = size
        self.x.frame.return_value = frame or (42, 123, *size)
        for step in range(count):
            game_geometry.poll(self.guard, self.outputs, self.x, ":2", "wayland-abc",
                               start + step * .3)

    def baseline(self, count=3):
        self.guard, self.outputs = game_geometry.Guard(), Mock()
        self.x.root_matches = Mock(side_effect=game_geometry._size)
        self.x.child_geometry.return_value = (0, 0, *self.old)
        self.observe_mode(self.old, 0, count)

    def test_only_previous_full_size_child_grows_once_then_can_shrink(self):
        self.baseline()
        self.observe_mode(self.output, 1, 1, frame=(42, 123, *self.old))
        self.observe_mode(self.output, 2, 2)
        self.x.lib.XResizeWindow.assert_not_called()
        self.observe_mode(self.output, 2.6, 10)
        self.x.lib.XResizeWindow.assert_called_once()
        _, xid, width, height = self.x.lib.XResizeWindow.call_args.args
        self.assertEqual((xid.value, width, height), (73, 1920, 1080))
        self.x.child_geometry.return_value = (0, 0, *self.output)
        self.observe_mode(self.output, 6)
        self.observe_mode(self.old, 7)
        self.assertEqual(self.x.lib.XResizeWindow.call_count, 2)
        _, xid, width, height = self.x.lib.XResizeWindow.call_args.args
        self.assertEqual((xid.value, width, height), (73, *self.old))

    def test_change_aspect_or_rotate_requires_proven_previous_child(self):
        for target in [(1920, 768), (1366, 1000), (768, 1366)]:
            with self.subTest(target=target):
                self.x.lib.XResizeWindow.reset_mock()
                self.baseline(count=2)
                self.observe_mode(target, 1)
                self.x.lib.XResizeWindow.assert_not_called()
                self.baseline()
                self.observe_mode(target, 1, 12)
                self.x.lib.XResizeWindow.assert_called_once()
                _, xid, width, height = self.x.lib.XResizeWindow.call_args.args
                self.assertEqual((xid.value, width, height), (73, *target))

    def test_never_enlarge_by_guessing_previous_mode(self):
        for count in (0, 1, 2):
            self.baseline(count)
            self.observe_mode(self.output, 1)
        self.baseline()
        self.observe_mode(self.output, 8)
        self.baseline()
        self.observe_mode(self.output, 1, frame=(42, 123, *self.old))
        self.baseline()
        self.x.child_geometry.return_value = (0, 0, 1280, 720)
        self.observe_mode(self.output, 1)
        self.x.lib.XResizeWindow.assert_not_called()

    def test_losing_proof_cancels_growth(self):
        for children in [(), (73, 74), (74,)]:
            self.baseline()
            self.x.children.return_value = children
            self.observe_mode(self.output, 1, 1)
            self.x.children.return_value = (73,)
            self.observe_mode(self.output, 2)
        self.baseline()
        self.observe_mode(None, 1, 1, frame=self.parent)
        self.observe_mode(self.output, 2)
        self.baseline()
        self.observe_mode(self.output, 1, frame=(43, 123, *self.output))
        self.x.lib.XResizeWindow.assert_not_called()

    def test_revalidate_immediately_before_growth(self):
        for name in ('frame', 'children', 'prop', 'identity', 'size'):
            with self.subTest(name=name):
                self.baseline()
                self.observe_mode(self.output, 1, 2)
                check, values = {
                    'frame': (self.x.frame, [self.parent, None]),
                    'children': (self.x.children, [(73,), (74,)]),
                    'prop': (self.x.prop, [(), (456,)]),
                    'identity': (self.identity, [True, False]),
                    'size': (self.outputs.size, [self.output, None]),
                }[name]
                check.side_effect = values
                self.observe_mode(self.output, 1.6, 1)
                check.side_effect = None
                self.observe_mode(self.output, 4)
                self.x.lib.XResizeWindow.assert_not_called()

    def test_no_shrink_inside_scaled_x11_root(self):
        self.guard, self.outputs = game_geometry.Guard(), Mock()
        self.x.child_geometry.side_effect = lambda xid: (
            (0, 0, 4800, 2700) if xid == self.x.root else (240, 0, 4320, 2700))
        self.observe_mode(self.output, 0, 12, frame=(42, 123, 4800, 2700))
        self.x.frame.assert_not_called()
        self.x.lib.XResizeWindow.assert_not_called()
        self.x.child_geometry.side_effect = None
        self.x.child_geometry.return_value = (0, 0, *self.output)
        self.observe_mode(self.output, 4, frame=(42, 123, 4800, 2700))
        self.x.lib.XResizeWindow.assert_called_once()

    def test_root_mismatch_cancels_proof_even_on_final_read(self):
        for checks in ([False], [True, True, True, False]):
            self.baseline()
            self.x.root_matches.side_effect = checks
            self.observe_mode(self.output, 1, min(3, len(checks)))
            self.assertIsNone(self.guard.matched)
            self.assertIsNone(self.guard.sample)
            self.x.root_matches.side_effect = game_geometry._size
            self.observe_mode(self.output, 2)
            self.x.lib.XResizeWindow.assert_not_called()

    def test_recheck_both_modes_before_parent_or_child_shrink(self):
        for frame in (self.parent, (42, 123, 4800, 2700)):
            for root_change in (True, False):
                self.baseline(0)
                self.x.child_geometry.return_value = (0, 0, 4800, 2700)
                self.observe_mode(self.output, 0, 2, frame=frame)
                if root_change:
                    self.x.root_matches.side_effect = [True, False]
                else:
                    self.outputs.size.side_effect = [self.output, self.old]
                self.observe_mode(self.output, .6, 1, frame=frame)
                self.assertIsNone(self.guard.sample)
                self.x.lib.XResizeWindow.assert_not_called()
