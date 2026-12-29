"""Game pacing is negotiated only for launchers. No game or GPU is needed."""
import gettext
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

from dd import core, game, display_link


class GameTests(unittest.TestCase):
    def test_target_bitrate_for_games(self):
        for app in ("steam.desktop", "Borderlands 2.desktop", "steam_app_49520.desktop"):
            for rate in game.RATES:
                with patch.object(game, "preferences", return_value=rate), \
                        patch.object(game, "video_available", return_value=True):
                    q = game.prepare(dict(app=app))
                self.assertEqual(game.video_args(q, dict(game_video=True)),
                                 ["--video=h264,bpf=" + str(60000000 // rate)])
                self.assertEqual(q["game_fps"], rate)

    def test_video_unavailable_has_no_uncompressed_fallback(self):
        for app in ("org.gnome.Calculator.desktop", "steam.desktop"):
            with self.subTest(app=app):
                with patch.object(game, "video_available", return_value=False):
                    with self.assertRaisesRegex(ValueError, "VIDEO_UNAVAILABLE"):
                        game.prepare(dict(app=app))
                with self.assertRaisesRegex(ValueError, "VIDEO_UNAVAILABLE"):
                    game.video_args(dict(app=app, game_video=True), dict(video_supported=False))
        with self.assertRaisesRegex(ValueError, "VIDEO_UNAVAILABLE"):
            game.video_args(dict(app="steam.desktop", game_video=True), dict(game_video=False))

    def test_not_an_app_wide_cap(self):
        with patch.object(game, "video_available", return_value=True):
            q = game.prepare(dict(app="org.gnome.Calculator.desktop"))
        self.assertNotIn("game_fps", q)
        self.assertIs(q["game_video"], True)
        for legacy_reply in ({}, {"game_video": False}):
            self.assertEqual(game.video_args(q, legacy_reply), ["--video=h264,bpf=1000000"])
        env = {}
        self.assertEqual(game.limit(dict(q, game_fps=120), ["calc"], env), ["calc"])
        self.assertFalse(env)

    def test_pacing(self):
        for wrapper in (None, "/usr/bin/mangohud"):
            env = {}
            with patch("shutil.which", return_value=wrapper):
                cmd = game.limit(dict(app="steam.desktop", game_fps=60), ["steam"], env)
            self.assertEqual(env["DXVK_FRAME_RATE"], "60")
            self.assertEqual(env["VKD3D_FRAME_RATE"], "60")
            self.assertEqual(cmd, ([wrapper] if wrapper else []) + ["steam"])
            if wrapper:
                self.assertIn("fps_limit=60", env["MANGOHUD_CONFIG"])

    def test_untrusted_rates(self):
        for value in (120.0, "60", True, 0, 144, -1):
            with self.assertRaises(ValueError):
                core.validate(dict(op="app.prepare", v=1, id="abc", app="steam.desktop",
                                   profile="auto", game_fps=value))

    def test_video_probe(self):
        with patch("subprocess.run") as run:
            run.return_value = Mock(returncode=0, stdout="features:\n  video: true\n")
            self.assertTrue(game.video_available())
            run.return_value.stdout = "video: false"
            self.assertFalse(game.video_available())
            run.side_effect = OSError
            self.assertFalse(game.video_available())

    def test_game_options(self):
        root = Path(__file__).resolve().parents[1]
        js = (root / "extension/performance.js").read_text()
        scenario = """
const _ = x => x, Main = {notify() {}};
class Action {
    constructor(text, cb) { this.label = {text}; this.activate = cb; }
    connect(name, cb) {this[name]=cb;}
}
const PopupMenu = {PopupSwitchMenuItem: Action};
const items = [];
let value = 60, pointer = false, changed;
gameOptions({addMenuItem:x=>items.push(x)}, {
    get_uint:()=>value, set_uint:(k,v)=>{value=v;return true},
    get_boolean:k=>pointer, set_boolean:(k,v)=>{if(k!=="game-pointer") throw Error(k);pointer=v;},
    connect:(k,cb)=>{changed=cb;return 1;},disconnect:()=>{changed=null;},
}, Action);
for (const expected of [90,120,60]) {
    items[0].activate();
    if (value !== expected || !items[0].label.text.includes(String(value))) throw Error('rate');
}
if (items.length !== 2) throw Error("unexpected video toggle");
if (items[1].label.text !== 'Jeux · retenir la souris')
    throw Error('shared pointer option');
items[1].toggled(null,true);
if (!pointer) throw Error("pointer toggle");
items[1].setToggleState=v=>{if(v)throw Error("release");};
pointer=false;changed();items[1].destroy();if(changed)throw Error("signal");
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "check.js"
            path.write_text("\n".join(line for line in js.splitlines() if not line.startswith("import ")) + scenario)
            subprocess.run(["gjs", "-m", path], check=True, timeout=5)

    def test_pointer_instructions_translated(self):
        po = Path(__file__).resolve().parents[1] / "extension/po/en.po"
        mo = subprocess.check_output(["msgfmt", "--check", "-o", "-", po], timeout=5)
        catalog = gettext.GNUTranslations(io.BytesIO(mo))
        messages = {
            "Compatibilité accrue · plein écran isolé sans MangoHud": ("enhanced compatibility", "isolated", "fullscreen", "without mangohud"),
            "Compatibilité accrue indisponible. Vérifiez le compagnon local et KWin.": ("enhanced compatibility", "unavailable"),
            "Jeux · retenir la souris": ("pointer",),
            "Mode isolé · clic pour capturer, touche Windows (Super) pour libérer": ("click", "super"),
            "Mode direct · Super + Maj + F11 pour libérer la souris": ("f11", "release"),
            "Avec « retenir la souris », cliquez dans le jeu pour contrôler la caméra. "
            "Appuyez sur Windows (Super) pour libérer la souris.": ("camera", "super", "click"),
        }
        for message, words in messages.items():
            with self.subTest(message=message):
                translation = catalog.gettext(message)
                self.assertNotEqual(translation, message)
                for word in words:
                    self.assertIn(word, translation.lower())

    def test_grant_replaces_only_selected_peer(self):
        prefs = Mock()
        values = ["pc@10.0.0.2"]
        prefs.get_strv.side_effect = lambda key: list(values)
        prefs.set_strv.side_effect = lambda key, v: values.__setitem__(slice(None), v) or True
        with patch.dict(os.environ, DD_SIMULATE="0"), patch("dd.shell_settings.settings", return_value=prefs), \
                patch("dd.display_link.destination", return_value="/profile"), \
                patch("dd.display_link.Gio.Settings.sync"), patch("dd.pair_keys.control_source", return_value="10.0.0.1"), \
                patch("dd.core.config", return_value={"peer_permissions": {"dell":["workspaces.list"]}}):
            self.assertTrue(display_link.access("dell", "allow")["automatic"])
            self.assertFalse(display_link.access("dell", "allow")["changed"])
            self.assertTrue(display_link.access("dell", "show")["automatic"])
            self.assertEqual(display_link.access("dell", "show")["remmina_profile"], "saved")
            with self.assertRaises(ValueError):
                display_link.access("unknown", "allow")
            self.assertFalse(display_link.access("dell", "deny")["automatic"])
            self.assertEqual(values, ["pc@10.0.0.2"])
