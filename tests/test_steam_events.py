import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dd.steam_events import launch_time, mark_launch, recent_events


class Events(unittest.TestCase):
    def test_filtered_and_bounded(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        log = root / ".steam/steam/logs/gameprocess_log.txt"
        log.parent.mkdir(parents=True)
        now = datetime.datetime(2026, 12, 29, 1).timestamp()
        self.assertEqual(recent_events(root, now), {})
        log.write_text("[2026-12-29 00:54:59] AppID 49520 adding PID 1\n"
                       "[2026-12-29 00:59:58] AppID 495200 adding PID 2\n"
                       "[2026-12-29 00:59:59] AppID 49520 no longer tracking PID 3, exit code -1\n")
        self.assertEqual(recent_events(root, now), {"game-recent-add": False, "game-recent-exit": True})
        log.write_text("[2026-12-29 01:00:00] AppID 49520 adding PID 2 as a tracked process\n")
        self.assertEqual(recent_events(root, now), {"game-recent-add": True, "game-recent-exit": False})
        log.write_bytes(log.read_bytes() + b"x" * 131072)
        self.assertEqual(recent_events(root, now), {})

    def test_filter_since_launch_inclusive(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        log = root / ".steam/root/logs/gameprocess_log.txt"
        log.parent.mkdir(parents=True)
        now = datetime.datetime(2026, 12, 29, 1).timestamp()
        log.write_text("[2026-12-29 00:59:57] AppID 49520 no longer tracking PID 42\n"
                       "[2026-12-29 00:59:58] AppID 49520 adding PID 43\n"
                       "[2026-12-29 01:00:01] AppID 49520 no longer tracking PID 43\n")
        self.assertEqual(recent_events(root, now, since=now - 2),
                         {"game-recent-add": True, "game-recent-exit": False})
        self.assertEqual(recent_events(root, now, since=now - 1),
                         {"game-recent-add": False, "game-recent-exit": False})

    def test_launch_marker_has_no_payload_and_isolated_demo(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=str(root), DD_SIMULATE="0"))
        state = root / "distributed-desktops"
        state.mkdir(mode=0o700)
        self.assertIsNone(launch_time())
        mark_launch()
        marker, = state.iterdir()
        self.assertEqual(marker.read_bytes(), b"")
        self.assertEqual(launch_time(), int(marker.stat().st_mtime))
        with patch.dict(os.environ, DD_SIMULATE="1"):
            self.assertIsNone(launch_time())
