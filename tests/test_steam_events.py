import datetime
from pathlib import Path
import tempfile
import unittest

from dd.steam_events import recent_events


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
        self.assertEqual(recent_events(root, now), {"game-recent-exit": True})
        log.write_text("[2026-12-29 01:00:00] AppID 49520 adding PID 2 as a tracked process\n")
        self.assertEqual(recent_events(root, now), {"game-recent-add": True})
        log.write_bytes(log.read_bytes() + b"x" * 131072)
        self.assertEqual(recent_events(root, now), {})
