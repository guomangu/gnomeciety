"""The optional video profile must leave all other game settings untouched."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dd import game_display as video

RAW = (b'[SystemSettings]\r\nResX=1608\r\nResY=1048\r\nFullscreen=False\r\n'
       b'WindowedFullscreen=False\r\nMisc=\xff\r\n[SystemSettingsEditor]\r\nResX=320\r\n')


class GameDisplay(unittest.TestCase):
    def test_profiles_and_original_backup(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = home / video.PREFIX / video.CONFIG
        path.parent.mkdir(parents=True)
        path.write_bytes(RAW)
        video.save(home, 'game-1080p')
        self.assertEqual(path.read_bytes(), RAW.replace(b'1608', b'1920').replace(b'1048', b'1080')
                         .replace(b'Fullscreen=False', b'Fullscreen=True', 1))
        video.save(home, 'game-720p')
        self.assertEqual(path.read_bytes(), RAW.replace(b'1608', b'1280').replace(b'1048', b'720'))
        backup, = home.rglob('*.bak')
        self.assertEqual(backup.read_bytes(), RAW)

    def test_invalid_and_missing(self):
        for bad in (RAW+RAW, b'', RAW.replace(b'ResY', b'ResX')):
            with self.assertRaises(ValueError):
                video.update(bad, 'game-720p')
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        video.save(home, 'game-720p')
        self.assertEqual(list(home.iterdir()), [])

    def test_opt_in_only(self):
        with patch.object(video, 'settings') as settings, patch.object(video, 'save') as save:
            settings.return_value.get_boolean.return_value = False
            video.apply('game-1080p')
            settings.return_value.get_boolean.return_value = True
            video.apply(None)
            save.assert_not_called()
