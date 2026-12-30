"""Run the real hotplug handlers with synthetic Mutter objects, without a session."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ChatWindowScaleTests(unittest.TestCase):
    def test_screen_change(self):
        code = (ROOT / 'extension/chatWindowScale.js').read_text()
        body = '\n'.join(line for line in code.splitlines() if not line.startswith('import '))
        fit = (ROOT / 'extension/windowFit.js').as_uri()
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / 'run.js'
            script.write_text(f"import {{fitFrame}} from '{fit}';\n" + body + MODEL)
            run = subprocess.run(['gjs', '-m', script], text=True, timeout=5,
                                 capture_output=True, env={'HOME': tmp, 'PATH': os.defpath})
            self.assertEqual(run.returncode, 0, run.stderr)


MODEL = """
const check = (v, reason) => { if (!v) throw Error(reason); };
let next = 0, scale = 1, moved = 0, painted = 0, blur = 0, time = 12, name = 'DP-6';
const handlers = new Map(), timers = new Map();
const signals = {
    connect(key, cb) { handlers.set(++next, [key, cb]); return next; },
    disconnect(id) { handlers.delete(id); },
};
function emit(key, ...args) {
    for (const [k, cb] of handlers.values())
        if (k === key) cb(null, ...args);
}
function flush() {
    for (const cb of timers.values()) cb();
    timers.clear();
}
const GLib = {Source:{remove: id => timers.delete(id)},
    timeout_add(_p, _t, cb) { timers.set(++next, cb); return next; }};
const Meta = {WindowType:{NORMAL:1}, WindowClientType:{X11:2}};
const ExtensionState = {ACTIVE: 1};
const area = {x:0,y:0,width:1920,height:1080};
const monitor = {...area, index:0};
const manager = {...signals, get_logical_monitors:() => [
    {get_number:()=>0, get_monitors:()=>[{get_connector:()=>name}]}]};
let frame = {x:60,y:60,width:1800,height:960};
const win = {get_window_type:()=>1, get_transient_for:()=>null, is_override_redirect:()=>false,
    is_fullscreen:()=>false, get_client_type:()=>2, get_wm_class:()=>'Chatgpt',
    get_wm_class_instance:()=>'chatgpt (/home/lab/.config/Codex)', get_monitor:()=>0,
    get_workspace:()=>1, get_frame_rect:()=>frame, get_user_time:()=>time, get_tile_match:()=>null,
    get_maximize_flags:()=>0, allows_move:()=>true, allows_resize:()=>true,
    get_work_area_for_monitor:()=>({...area,x:monitor.x}),
    get_compositor_private:()=>({queue_redraw(){painted++;}}), blur_actor:{},
    move_resize_frame(_user,x,y,width,height){moved++;frame={x,y,width,height};}};
const owner = {meta_windows:new Set([win]), update_size(){blur++;}};
const Main = {overview:signals, layoutManager:{monitors:[monitor,{index:1}]},
    extensionManager:{lookup:()=>({state:1,metadata:{version:81},stateObj:{_applications_blur:owner}})}};
const global = {backend:{get_monitor_manager:()=>manager}, display:{...signals,
    get_primary_monitor:()=>0,get_monitor_scale:i=>i ? scale : 1,
    list_all_windows:()=>[win,{...win,get_wm_class:()=>'Other'}]}};
const guard = new ChatWindowScale();
emit('monitors-changing');
scale = 2.5;
monitor.x = 1366;
frame = {x:1426,y:60,width:600,height:320};
emit('monitors-changed');
emit('monitors-changed');
check(timers.size === 1, 'duplicate');
flush();
check(moved === 1 && frame.x === 1426 && frame.width === 1800 && frame.height === 960, 'restore');
check(painted === 1 && blur === 1, 'refresh only Codex');
emit('monitors-changing');
scale = 1;
frame = {x:0,y:0,width:900,height:960};
emit('monitors-changed');
flush();
check(moved === 1 && painted === 2, 'normal tiling');
emit('monitors-changing');
scale = 2.5;
frame = {x:0,y:0,width:300,height:320};
emit('monitors-changed');
emit('grab-op-begin',win);
flush();
check(moved === 1 && painted === 2, 'manual move');
emit('monitors-changing');
name='DP-7';
emit('monitors-changed');
flush();
check(painted === 2, 'replacement monitor');
emit('monitors-changing');
emit('monitors-changed');
guard.destroy();
check(!handlers.size && !timers.size, 'cleanup');
"""
