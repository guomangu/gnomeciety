"""Exercise Shell events without touching live windows or sessions."""
from pathlib import Path
import subprocess
import unittest


class Imported(unittest.TestCase):
    def exercise(self, scenario):
        root = Path(__file__).resolve().parents[1] / "extension"
        code = "\n".join(line.removeprefix("export ") for path in ("windowFit.js", "importedWindows.js")
                         for line in (root / path).read_text().splitlines() if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", code + SETUP + scenario], text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_game_keeps_own_frame(self):
        self.exercise("""
win.get_title = () => "Borderlands 2 (32-bit, DX9)";
map();
flush();
check(moves === 0);
""")

    def test_map_drag_and_restore(self):
        self.exercise("""
map();
flush();
check(moves === 1 && frame.width === 1000 && frame.height === 500 && frame.y === 30);
display.emit('grab-op-begin', win, 1);
area = {x:-2000,y:-50,width:2000,height:1300};
win.emit('notify::main-monitor');
flush();
check(moves === 1);
display.emit('grab-op-end', win, 1);
flush();
check(moves === 2 && frame.width === 1600 && frame.x === -1600);
display.emit('grab-op-begin', win, 99);
frame.width = 400;
frame.height = 300;
win.emit('size-changed');
display.emit('grab-op-end', win, 99);
flush();
display.emit('workareas-changed');
flush();
check(moves === 2 && frame.width === 400);
""")

    def test_exclusions(self):
        self.exercise("""
owned = false;
map(); flush();
check(!moves && !win.handlers.size);
owned = true;
win.is_fullscreen = () => true;
map(); flush();
check(!moves);
win.is_fullscreen = () => false;
win.get_maximize_flags = () => 3;
display.emit('workareas-changed'); flush();
check(!moves);
win.get_maximize_flags = () => 0;
win.emit('notify::main-monitor');
win.emit('unmanaged');
flush();
check(!moves && !win.handlers.size);
""")

    def test_late_size_and_teardown(self):
        self.exercise("""
frame = {x:0,y:30,width:300,height:150};
map(); flush();
check(!moves);
frame.width = 1600;
frame.height = 800;
win.emit('size-changed');
flush(); flush();
check(moves === 1);
display.emit('workareas-changed');
tracker.destroy(); flush();
check(!win.handlers.size && !display.handlers.size && !wm.handlers.size && moves === 1);
""")

    def test_tiler_already_enabled_before_start(self):
        self.exercise("""
tracker.destroy();
let requests = 0;
global.get_window_actors = () => [{meta_window:win}];
const delegated = new ImportedWindows((_pid, done) => {requests++; done(true);});
check(delegated.delegated === false);
delegated.setDelegated(true);
delegated.start();
map();
delegated.track(win);
display.emit('workareas-changed');
flush();
check(delegated.delegated && !moves && !requests && !win.handlers.size);
delegated.setDelegated(false);
delegated.setDelegated(false);
flush();
check(!delegated.delegated && requests === 1 && moves === 1);
delegated.destroy();
check(!win.handlers.size && !display.handlers.size && !wm.handlers.size);
""")

    def test_delegation_cancels_resize_and_blocks_manual_tracking(self):
        self.exercise("""
map();
check(timers.size === 1);
tracker.setDelegated(true);
check(!timers.size && !win.handlers.size);
tracker.identify = () => {throw Error('unexpected identification');};
map();
tracker.track(win);
display.emit('grab-op-begin', win, 1);
win.emit('notify::main-monitor');
display.emit('grab-op-end', win, 1);
display.emit('workareas-changed');
flush();
check(!moves && !timers.size);
tracker.destroy();
check(!win.handlers.size && !display.handlers.size && !wm.handlers.size);
""")

    def test_delegation_invalidates_pending_replies_across_resume(self):
        self.exercise("""
const replies = [];
tracker.identify = (_pid, done) => replies.push(done);
map();
tracker.setDelegated(true);
check(!win.handlers.size);
global.get_window_actors = () => [{meta_window:win}];
tracker.setDelegated(false);
check(replies.length === 2);
replies[0](true);
flush();
check(!moves);
replies[1](true);
flush();
check(moves === 1);
tracker.setDelegated(true);
tracker.destroy();
check(!timers.size && !win.handlers.size && !display.handlers.size && !wm.handlers.size);
""")

    def test_stale_reply(self):
        self.exercise("""
let answer;
tracker.identify = (_pid, done) => answer = done;
map();
win.emit('unmanaged');
answer(true); flush();
check(!moves && !win.handlers.size);
""")


SETUP = """
function check(value) {if (!value) throw Error('failed');}
let n=0, moves=0, owned=true;
const timers = new Map();
const GLib = {timeout_add(_, ms, cb) {timers.set(++n,cb); return n;},
    get_monotonic_time: () => 1, Source:{remove:id=>timers.delete(id)}};
function flush() {const tasks=[...timers.values()]; timers.clear(); tasks.forEach(fn=>fn());}
const Meta = {WindowType:{NORMAL:1}, WindowClientType:{WAYLAND:0},
    GrabOp:{MOVING:1, MOVING_UNCONSTRAINED:2, KEYBOARD_MOVING:3}};
class Signals {
    handlers = new Map();
    connect(key, fn) {this.handlers.set(++n,[key,fn]); return n;}
    disconnect(id) {this.handlers.delete(id);}
    emit(key,...args) {for(const [k,f] of this.handlers.values()) if(k===key) f(this,...args);}
}
const wm = new Signals(), display = new Signals();
const global = {display, window_manager:wm, get_window_actors:()=>[]};
let area = {x:0,y:30,width:1000,height:600}, frame = {x:0,y:0,width:1600,height:800};
const win = Object.assign(new Signals(), {
    get_window_type:()=>1, get_client_type:()=>0, get_pid:()=>123, get_transient_for:()=>null,
    get_monitor:()=>0, is_fullscreen:()=>false, get_maximize_flags:()=>0, get_tile_match:()=>null,
    allows_move:()=>true, allows_resize:()=>true, get_frame_rect:()=>frame,
    get_work_area_for_monitor:()=>area, move_resize_frame(user,x,y,width,height) {
        check(!user); moves++; frame = {x,y,width,height}; this.emit('size-changed');
    }
});
const tracker = new ImportedWindows((pid,done)=>done(owned));
tracker.start();
function map() {wm.emit('map', {meta_window:win});}
"""
