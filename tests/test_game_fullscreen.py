"""Replay fullscreen Borderlands on the Dell's three logical outputs in GJS."""
from pathlib import Path
import os
import subprocess
import unittest


class GameFullscreenTest(unittest.TestCase):
    def run_case(self, scenario):
        module = Path(__file__).resolve().parents[1] / "extension/gameFullscreen.js"
        source = "\n".join(line.removeprefix("export ") for line in module.read_text().splitlines()
                           if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", source + FIXTURE + scenario],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mutter_api(self):
        path = Path("/usr/lib64/mutter-51")
        if not (path / "Clutter-51.typelib").exists():
            self.skipTest("Mutter 51 typelibs unavailable")
        env = dict(os.environ, GI_TYPELIB_PATH=str(path), LD_LIBRARY_PATH=str(path))
        subprocess.run(["gjs", "-c", """
imports.gi.versions.Clutter = imports.gi.versions.Meta = '51';
const {Clutter, GObject, Meta} = imports.gi;
const prop = Clutter.Actor.list_properties().find(p => p.name === 'has-clip');
if (prop?.value_type.name !== 'gboolean' ||
    !Object.getOwnPropertyDescriptor(Clutter.Actor.prototype, 'has_clip')?.get)
    throw Error('Clutter.Actor.has_clip must be a boolean property');
for (const name of ['set_clip', 'get_clip', 'remove_clip', 'transform_stage_point'])
    if (typeof Clutter.Actor.prototype[name] !== 'function') throw Error(name);
if (!Meta.Window.list_properties().some(p => p.name === 'main-monitor') ||
    !GObject.signal_lookup('highest-scale-monitor-changed', Meta.Window))
    throw Error('missing monitor notifications');
"""], env=env, check=True, timeout=5)

    def test_move_and_scale(self):
        self.run_case("""
flush();
expect([[false, 1366, 0, 1920, 1080]]);
display.emit('grab-op-begin', win);
monitor = 2;
win.emit('position-changed');
flush();
expect([[false, 1366, 0, 1920, 1080]]);
display.emit('grab-op-end', win);
flush();
expect([[false, 1366, 0, 1920, 1080], [false, 1750, 1080, 1536, 960]]);
moves.length = 0;
Object.assign(monitors[2], {width: 1920, height: 1200, geometry_scale: 2});
Main.layoutManager.emit('monitors-changed');
flush();
expect([[false, 1750, 1080, 1920, 1200]]);
monitor = 1;
win.emit('position-changed');
flush();
expect([[false, 1750, 1080, 1920, 1200], [false, 0, 312, 1366, 768]]);
""")

    def test_no_feedback_when_game_rejects_resize(self):
        self.run_case("""
accept = false;
flush();
expect([[false, 1366, 0, 1920, 1080]]);
monitor = 2;
win.emit('position-changed');
flush();
expect([[false, 1366, 0, 1920, 1080], [false, 1750, 1080, 1536, 960]]);
""")

    def test_retry_only_after_stable_frame(self):
        self.run_case("""
accept = false;
flush();
win.emit('size-changed');
flush();
expect([[false, 1366, 0, 1920, 1080]]);
frame = {...monitors[0]};
win.emit('size-changed');
flush();
expect([[false, 1366, 0, 1920, 1080]]);
accept = true;
frame.width = 3840;
frame.height = 2400;
win.emit('size-changed');
flush();
expect([[false, 1366, 0, 1920, 1080], [false, 1366, 0, 1920, 1080]]);
""")

    def test_scope_and_stale_focus(self):
        self.run_case("""
fullscreen = false;
frame = {x: 1500, y: 100, width: 1280, height: 720};
win.emit('notify::fullscreen');
flush();
fullscreen = true;
title = 'Steam';
display.emit('notify::focus-window');
flush();
title = 'Borderlands 2 (32-bit, DX9)';
monitor = -1;
display.emit('notify::focus-window');
flush();
monitor = 0;
display.emit('notify::focus-window');
focus = null;
display.emit('notify::focus-window');
flush();
expect([]);
focus = win;
display.emit('notify::focus-window');
flush();
expect([[false, 1366, 0, 1920, 1080]]);
""")

    def test_actor_clip_is_local_and_reversible(self):
        self.run_case("""
flush();
if (JSON.stringify(clip) !== '[0,0,1920,1080]')
    throw Error('actor clip outside its monitor: ' + JSON.stringify(clip));
display.emit('grab-op-begin', win);
if (clip) throw Error('retained actor clip during drag');
monitor = 2;
display.emit('grab-op-end', win);
flush();
if (JSON.stringify(clip) !== '[0,0,1536,960]')
    throw Error('stale clip after move: ' + JSON.stringify(clip));
guard.destroy();
if (clip) throw Error('retained actor clip after disable');
""")

    def test_scaled_actor_and_late_title(self):
        self.run_case("""
title = 'Steam';
win.emit('notify::title');
flush();
expect([]);
title = 'Borderlands 2 (32-bit, DX9)';
win.emit('notify::title');
actor.transform_stage_point = (x, y) => [true, (x - frame.x) * 2.5, (y - frame.y) * 2.5];
monitor = 2;
flush();
expect([[false, 1750, 1080, 1536, 960]]);
if (JSON.stringify(clip) !== '[0,0,3840,2400]')
    throw Error('clip not converted to actor coordinates');
win.emit('unmanaged');
if (clip || timers.size) throw Error('stale clip after close');
""")

    def test_preserve_foreign_clip(self):
        self.run_case("""
const prior = clip = [10, 20, 80, 50];
flush();
guard.destroy();
if (clip !== prior) throw Error('overwrote another extension’s clip');
""")

    def test_exact_frame_and_teardown(self):
        self.run_case("""
frame = {...monitors[0]};
flush();
expect([]);
monitor = 1;
win.emit('position-changed');
guard.destroy();
if (timers.size || listeners.size)
    throw Error('live timer or signal after disable');
flush();
expect([]);
""")


FIXTURE = """
let serial = 0;
const timers = new Map(), listeners = new Map(), moves = [];
const GLib = {
    PRIORITY_DEFAULT: 0, SOURCE_REMOVE: false,
    Source: {remove: id => timers.delete(id)},
    timeout_add(priority, delay, cb) { timers.set(++serial, cb); return serial; },
};
function flush() {
    for (let round = 0; round < 5 && timers.size; round++) {
        for (const [id, cb] of [...timers]) {
            if (timers.delete(id) && cb()) timers.set(id, cb);
        }
    }
    if (timers.size) throw Error('resize loop');
}
function emitter() {
    return {
        connect(name, cb) { listeners.set(++serial, [this, name, cb]); return serial; },
        disconnect(id) { listeners.delete(id); },
        emit(event, ...args) {
            for (const [obj, name, cb] of [...listeners.values()])
                if (obj === this && event === name) cb(this, ...args);
        },
    };
}
function expect(expected) {
    if (JSON.stringify(moves) !== JSON.stringify(expected))
        throw Error('unexpected geometry requests: ' + JSON.stringify(moves));
}
const monitors = [
    {index: 0, x: 1366, y: 0, width: 1920, height: 1080, geometry_scale: 1},
    {index: 1, x: 0, y: 312, width: 1366, height: 768, geometry_scale: 1},
    {index: 2, x: 1750, y: 1080, width: 1536, height: 960, geometry_scale: 2.5},
];
const Meta = {WindowType: {NORMAL: 0}};
const Main = {
    layoutManager: {...emitter(), monitors, primaryIndex: 0},
    sessionMode: {...emitter(), currentMode: 'user'},
    overview: {...emitter(), visible: false},
};
let monitor = 0, title = 'Borderlands 2 (32-bit, DX9)', fullscreen = true, accept = true;
let frame = {x: 1366, y: 0, width: 3840, height: 2400};
let clip = null;
const actor = {
    ...emitter(), get has_clip() { return !!clip; }, get_clip: () => clip,
    set_clip(...rect) { clip = rect; }, remove_clip() { clip = null; },
    transform_stage_point: (x, y) => [true, x - frame.x, y - frame.y],
};
const win = {
    get_compositor_private: () => actor,
    ...emitter(), minimized: false,
    get_title: () => title, get_monitor: () => monitor, get_window_type: () => 0,
    is_fullscreen: () => fullscreen, get_transient_for: () => null, get_frame_rect: () => frame,
    move_resize_frame(user, x, y, width, height) {
        moves.push([user, x, y, width, height]);
        if (accept) frame = {x, y, width, height};
        this.emit('size-changed');
        this.emit('position-changed');
    },
};
let focus = win;
const display = {...emitter(), get_focus_window: () => focus};
const global = {display};
const guard = new GameFullscreen();
"""
