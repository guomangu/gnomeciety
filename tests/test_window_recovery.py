"""Exercise the actual GNOME event handlers against a deterministic main loop."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class RecoverySignals(unittest.TestCase):
    def run_case(self, case):
        root = Path(__file__).resolve().parents[1] / "extension"
        module = (root / "windowRecovery.js").read_text()
        body = "\n".join(line for line in module.splitlines() if not line.startswith("import "))
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "test.js"
            script.write_text("import {recoveryGeometry} from '" + (root / "recoveryGeometry.js").as_uri()
                              + "';\n" + body + FIXTURE + case)
            result = subprocess.run(["gjs", "-m", script], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_drag_and_recheck(self):
        self.run_case("""
emit('grab-op-begin', win);
emit('map', {meta_window:win});
flush();
check(!moves.length, 'interrupted drag');
emit('grab-op-end', win);
check(!moves.length, 'no delay');
flush();
check(JSON.stringify(moves) === '[[false,1920,344,1246,736]]', 'capture not fixed');
check(!timers.size, 'feedback loop');
emit('grab-op-end', win);
frame = {x:1920,y:350,width:850,height:500};
flush();
check(moves.length === 1, 'fought tiler');
""")

    def test_pending_changes(self):
        self.run_case("""
guard.update(outputs);
check(timers.size === 1, 'repeated schedule');
enabled = false;
flush();
enabled = true;
emit('grab-op-end', win);
live = [];
flush();
live = [win];
emit('grab-op-end', win);
monitors[1].y++;
flush();
monitors[1].y--;
emit('grab-op-end', win);
guard.clear();
flush();
check(!moves.length && !signals.size && !timers.size, 'stale correction');
""")

    def test_move_only_and_exclusions(self):
        self.run_case("""
frame.height = 550;
win.is_fullscreen = () => true;
flush();
check(!moves.length, 'fullscreen');
win.is_fullscreen = () => false;
win.allows_resize = () => false;
emit('map', {meta_window:win});
flush();
check(JSON.stringify(moves) === '[[false,1920,344]]', 'move must preserve size');
guard.update([]);
check(!signals.size, 'disconnected display');
""")


FIXTURE = """
const check = (ok,msg) => {if (!ok) throw Error(msg);};
let serial = 0, enabled = true;
const signals = new Map(), timers = new Map(), moves = [];
const emitter = {connect(name,fn){signals.set(name,fn);return name;},
    disconnect(id){signals.delete(id);}};
const emit = (name,...args) => signals.get(name)(null,...args);
const GLib = {Source:{remove:id=>timers.delete(id)},timeout_add:(_p,_ms,fn)=>{
    timers.set(++serial,fn);return serial;}};
function flush(){for(const [id,fn] of [...timers]){timers.delete(id);fn();}}
const Meta = {WindowType:{NORMAL:0},TabList:{NORMAL:0}};
const monitors = [{index:0,x:0,y:0,width:1920,height:1080},
    {index:1,x:1920,y:312,width:1366,height:768}];
const outputs = monitors.map(m=>({...m,names:[m.index?'Meta-0':'DP-6'],virtual:m.index===1}));
const Main = {layoutManager:{monitors},overview:emitter};
let frame = {x:1486,y:216,width:1246,height:788};
const win = {get_window_type:()=>0,get_frame_rect:()=>frame,get_transient_for:()=>null,
    is_skip_taskbar:()=>false,is_fullscreen:()=>false,get_maximize_flags:()=>0,
    get_tile_match:()=>null,allows_move:()=>true,allows_resize:()=>true,
    get_work_area_for_monitor:i=>i?{x:1920,y:344,width:1366,height:736}:monitors[0],
    move_frame:(...args)=>moves.push(args),move_resize_frame:(...args)=>moves.push(args)};
let live = [win];
const global = {window_manager:emitter,display:{...emitter,get_tab_list:()=>live},
    workspace_manager:{get_active_workspace:()=>0}};
const guard = new WindowRecovery({get_boolean:()=>enabled});
guard.update(outputs);
"""
