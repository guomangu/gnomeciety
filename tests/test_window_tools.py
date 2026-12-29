"""Local preferences must preserve other applications and support repeated use."""
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from dd import codex_frame, window_tools


class LocalTools(TestCase):
    def test_float_preserves_configuration(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = root / 'config.json'
        initial = b'{"float":[{"class":"Other"}],"example":42}'
        path.write_bytes(initial)
        self.assertEqual(window_tools.floating(path), 'changed')
        self.assertEqual(window_tools.floating(path), 'present')
        backup, = root.glob('*.bak')
        self.assertEqual(backup.read_bytes(), initial)
        self.assertEqual(json.loads(path.read_text()),
                         {'float': [{'class':'Other'}, *window_tools.FLOAT], 'example': 42})

    def test_refuse_symlink_and_invalid_config(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = root / 'config.json'
        path.write_bytes(b'{"float":false}')
        link = root / 'alias'
        link.symlink_to(path)
        for name in (link, path):
            with self.assertRaises(ValueError):
                window_tools.floating(name)
        self.assertFalse(list(root.glob('*.bak')))

    def test_codex_layout_and_ambiguous_scale(self):
        layout = [('DP-6',0,0,1920,1080), ('eDP-1',192,1080,1536,960),
                  ('Meta-0',1920,312,1366,768)]
        self.assertEqual(codex_frame.target(layout,9858,6120), (3,5940,1116,3738,1944))
        self.assertIsNone(codex_frame.target(layout,9858,6121))
        self.assertIsNone(codex_frame.target(layout[:-1],5760,6120))
        self.assertIsNone(codex_frame.target(layout+[layout[-1]],9858,6120))

    def test_require_unique_codex_window(self):
        props = b'WM_CLASS(STRING) = "chatgpt (/home/test/.config/Codex)", "Chatgpt"\nwindow state: Normal'
        for second, expected in [(props,None),(b'Firefox',1),(props+b'MAXIMIZED',1)]:
            with patch.object(codex_frame,'prop',side_effect=[b'0x1, 0x2',props,second]):
                self.assertEqual(codex_frame.candidate(),expected)
