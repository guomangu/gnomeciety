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
        body = (root / "windowFit.js").read_text() + "\n" + body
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
emit('grab-op-end', win, Meta.GrabOp.MOVING);
check(!moves.length, 'no delay');
flush();
check(JSON.stringify(moves) === '[[false,1920,344,1246,736]]', 'capture not fixed');
check(!timers.size, 'feedback loop');
emit('grab-op-end', win, Meta.GrabOp.MOVING);
frame = {x:1920,y:350,width:850,height:500};
flush();
check(moves.length === 1, 'fought tiler');
""")

    def test_virtual_transfer(self):
        self.run_case("""
frame = {x:1950,y:400,width:1200,height:900};
function drop(from, to, op = Meta.GrabOp.MOVING) {
    monitor = from;
    emit('grab-op-begin', win, op);
    monitor = to;
    emit('grab-op-end', win, op);
    flush();
}
win.get_wm_class = () => "steam_app_49520";
drop(0, 1);
check(!moves.length, "game geometry must remain under client control");
win.get_wm_class = () => null;
win.get_tile_match = () => win;
drop(0, 1);
win.get_tile_match = () => null;
win.get_min_size = () => [true,500,800];
drop(0, 1);
check(!moves.length, 'tiling or excessive minimum');
win.get_min_size = () => [true,500,500];
drop(0, 1, Meta.GrabOp.KEYBOARD_MOVING);
check(JSON.stringify(moves) === '[[false,1950,344,1200,736]]', 'virtual transfer');
check(!timers.size, 'repeated configure');
frame = {x:20,y:400,width:1200,height:900};
drop(1, 0);
check(JSON.stringify(moves[1]) === '[false,20,180]', 'physical return still overflows');
frame = {x:1650,y:400,width:500,height:300};
drop(0, 0);
check(JSON.stringify(moves[2]) === '[false,1420,400]', 'same screen drop');
drop(0, 1, Meta.GrabOp.RESIZING_N);
check(JSON.stringify(moves[3]) === '[false,1920,400]', 'resize end ignored');
""")

    def test_physical_layout_and_monitor_changes(self):
        self.run_case("""
guard.update(outputs.map(output => ({...output,virtual:false,names:['DP-'+output.index]})));
flush();
check(moves.length === 1, 'oversized mapped frame on physical monitors');
frame = {x:1650,y:400,width:500,height:300};
monitor = 0;
emit('window-entered-monitor', monitor, win);
emit('workareas-changed');
flush();
check(JSON.stringify(moves[1]) === '[false,1420,400]', 'monitor change or duplicate event');
emit('grab-op-begin', win, Meta.GrabOp.MOVING);
emit('window-entered-monitor', 1, win);
emit('workareas-changed');
flush();
check(moves.length === 2, 'drag interrupted by monitor change');
monitor = 1;
emit('grab-op-end', win, Meta.GrabOp.MOVING);
flush();
check(JSON.stringify(moves[2]) === '[false,1920,400]', 'destination after release');
check(moves.length === 3 && !timers.size, 'feedback on monitor change');
""")

    def test_single_screen_after_unplug_and_maximized_exclusion(self):
        self.run_case("""
monitors.pop();
monitor = 0;
frame = {x:2100,y:400,width:900,height:400};
win.get_maximize_flags = () => 3;
guard.update([outputs[0]]);
flush();
check(!moves.length, 'maximized window changed');
win.get_maximize_flags = () => 0;
emit('workareas-changed');
flush();
check(JSON.stringify(moves) === '[[false,1020,400]]', 'window left outside sole monitor');
guard.clear();
check(!signals.size && !timers.size, 'unplug signal leak');
""")

    def test_shadow_extents_and_overview(self):
        self.run_case("""
frame = {x:0,y:0,width:1920,height:1080};
monitor = 0;
win.get_buffer_rect = () => ({x:-14,y:-14,width:1948,height:1108});
Main.overview.visible = true;
flush();
check(!moves.length, 'adjustment in overview');
Main.overview.visible = false;
emit('hidden');
flush();
check(JSON.stringify(moves) === '[[false,14,14,1892,1052]]', 'shadow overflows screen');
""")

    def test_topology_refresh_during_drag(self):
        self.run_case("""
emit('grab-op-begin', win);
guard.invalidate();
guard.update(outputs);
emit('map', {meta_window:win});
flush();
check(!moves.length, 'layout refresh broke drag lock');
emit('grab-op-end', win, Meta.GrabOp.MOVING);
flush();
check(moves.length === 1 && !timers.size, 'missing or repeated correction after refresh');
""")

    def test_pending_changes(self):
        self.run_case("""
guard.update(outputs);
check(timers.size === 1, 'repeated schedule');
enabled = false;
flush();
enabled = true;
emit('grab-op-end', win, Meta.GrabOp.MOVING);
live = [];
flush();
live = [win];
emit('grab-op-end', win, Meta.GrabOp.MOVING);
monitors[1].y++;
flush();
monitors[1].y--;
emit('grab-op-end', win, Meta.GrabOp.MOVING);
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
const Meta = {GrabOp:{MOVING:1,MOVING_UNCONSTRAINED:1025,KEYBOARD_MOVING:257,RESIZING_N:32769},WindowType:{NORMAL:0},TabList:{NORMAL:0}};
const monitors = [{index:0,x:0,y:0,width:1920,height:1080},
    {index:1,x:1920,y:312,width:1366,height:768}];
const outputs = monitors.map(m=>({...m,names:[m.index?'Meta-0':'DP-6'],virtual:m.index===1}));
const Main = {layoutManager:{monitors},overview:emitter};
let frame = {x:1486,y:216,width:1246,height:788};
let monitor = 1;
const win = {get_monitor:()=>monitor,get_min_size:()=>[false,0,0],get_window_type:()=>0,get_frame_rect:()=>frame,get_transient_for:()=>null,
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
