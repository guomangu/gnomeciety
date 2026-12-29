"""Check logical monitor clips and ownership independently of a running Shell."""
from pathlib import Path
import subprocess
import unittest


class IsolatedBoundsTests(unittest.TestCase):
    def test_independent_monitors_and_lifecycle(self):
        self.run_gjs(SCENARIO)

    def test_fullscreen_cycle_and_buffer_intersection(self):
        self.run_gjs(TRANSITION)

    def run_gjs(self, scenario):
        path = Path(__file__).resolve().parents[1] / "extension/isolatedBounds.js"
        source = "\n".join(line.removeprefix("export ") for line in path.read_text().splitlines()
                           if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", STUBS + source + scenario],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)


STUBS = """
class Signals {
    handlers = new Map();
    connect(name, cb) { this.handlers.set(name, cb); return name; }
    disconnect(name) { this.handlers.delete(name); }
    emit(name, ...args) { this.handlers.get(name)?.(this, ...args); }
}
const Meta = {WindowClientType:{WAYLAND:1}, WindowType:{NORMAL:2}};
const Main = {layoutManager:new Signals(), overview:new Signals(), sessionMode:new Signals()};
Main.sessionMode.currentMode = 'user';
const monitors = Main.layoutManager.monitors = [
    {x:-1536,y:0,width:1536,height:960,geometry_scale:2.5},
    {x:0,y:0,width:1920,height:1080,geometry_scale:1}
];
const global = {display:new Signals(), window_manager:new Signals(), get_window_actors:()=>actors};
function make(pid, index) {
    const win = new Signals();
    const actor = {meta_window:win, get_clip(){return this.clip;},
        get has_clip(){return !!this.clip;}, set_clip(...clip){this.clip=clip;},
        remove_clip(){this.clip=null;}};
    Object.assign(win, {get_client_type:()=>1, get_window_type:()=>2, get_transient_for:()=>null,
        get_title:()=>'KDE Wayland Compositor test', get_pid:()=>pid, fullscreen:true,
        is_fullscreen(){return this.fullscreen;},
        unmake_fullscreen(){this.fullscreen=false; this.emit('notify::fullscreen');},
        make_fullscreen(){this.fullscreen=true; this.emit('notify::fullscreen');},
        get_compositor_private:()=>actor, get_monitor:()=>index, get_frame_rect:()=>win.frame ?? monitors[index],
        get_buffer_rect:()=>win.buffer ?? ({x:monitors[index].x-7,y:-2,
            width:monitors[index].width+14,height:monitors[index].height+4}),
        move(i){index=i; win.emit('position-changed');}});
    return actor;
}
const actors = [make(10,0), make(11,1), make(12,0), make(13,1), make(14,0)];
function check(actor, expected='') {
    const actual = actor.clip?.join() ?? '';
    if (actual !== expected) throw Error(actual + ' expected ' + expected);
}
"""
SCENARIO = """
const [a,b,c,d,e] = actors;
d.set_clip(1,2,3,4);
let pending;
const bounds = new IsolatedBounds((pid, done) => {
    if (pid === 14) pending=done;
    else done(pid!==12);
});
check(a,'7,2,1536,960'); check(b,'7,2,1920,1080'); check(c); check(d,'1,2,3,4');
global.display.emit('grab-op-begin', a.meta_window);
a.meta_window.move(1);
check(a); check(b,'7,2,1920,1080');
global.display.emit('grab-op-end', a.meta_window);
check(a,'7,2,1920,1080');
Main.overview.visible=true; Main.overview.emit('showing');
check(a); check(b);
Main.overview.visible=false; Main.overview.emit('hidden');
check(a,'7,2,1920,1080');
b.set_clip(8,9,10,11);
bounds.destroy(); pending(true);
check(a); check(b,'8,9,10,11'); check(c); check(d,'1,2,3,4'); check(e);
if (actors.some(actor => actor.meta_window.handlers.size)) throw Error('signals leaked');
"""

TRANSITION = """
const [a,b,c] = actors;
const bounds = new IsolatedBounds((pid, done) => done(pid!==12));
const win = b.meta_window;
win.frame = {x:-1440,y:-810,width:4800,height:2700};
win.buffer = {...win.frame};
win.emit('size-changed');
check(b,'1440,810,1920,1080');
bounds.begin(win);
win.unmake_fullscreen();
check(b,'1440,810,1920,1080');
win.move(0);
check(b,'0,810,1440,960');
win.buffer = {x:-1600,y:200,width:1000,height:800};
win.emit('size-changed');
check(b,'64,0,936,760');
win.move(1);
check(b,'0,0,0,0');
global.display.emit('grab-op-begin', win);
win.move(0);
check(b);
global.display.emit('grab-op-end', win);
check(b,'64,0,936,760');
win.make_fullscreen();
bounds.end(win);
check(b,'64,0,936,760');
win.unmake_fullscreen();
check(b);
bounds.begin(win);
bounds.begin(win);
bounds.end(win);
check(b,'64,0,936,760');
bounds.end(win);
check(b);
bounds.begin(c.meta_window);
c.meta_window.unmake_fullscreen();
check(c);
bounds.end(c.meta_window);
bounds.begin(win);
win.emit('unmanaged');
bounds.end(win);
check(b);
if (win.handlers.size) throw Error('closed window still connected');
bounds.begin(a.meta_window);
a.meta_window.unmake_fullscreen();
check(a,'7,2,1536,960');
bounds.destroy();
bounds.end(a.meta_window);
check(a);
"""
