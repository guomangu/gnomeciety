"""GNOME Shell pointer dwell with no mouse capture or real overview."""
import subprocess
from pathlib import Path
import unittest


class Corner(unittest.TestCase):
    def test_dwell(self):
        src = Path(__file__).resolve().parents[1] / "extension/corner.js"
        code = "\n".join(line.removeprefix("export ") for line in src.read_text().splitlines()
                         if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", code + SCENARIO], text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)


SCENARIO = """
let pointer = [20, 20, 0], opened = 0, timer = null, enabled=true, native=true;
function check(ok) { if (!ok) throw Error('corner'); }
class Signals {
    connect(key, fn) {this[key]=fn;return key;}
    disconnect(key) {delete this[key];}
}
const _ = text=>text, tracker = new Signals(), layout = new Signals();
const Clutter = {ModifierType:{BUTTON1_MASK:256, BUTTON2_MASK:512, BUTTON3_MASK:1024}};
const Shell = {ActionMode:{NORMAL:1}};
const Gio = {Settings:class extends Signals {get_boolean(){return native;}}};
const PopupMenu = {PopupSwitchMenuItem:class extends Signals {
    setToggleState(value) { this.state = value; this.toggled?.(this, value); }
}};
const GLib = {timeout_add: (_p,ms,fn)=>{check(ms===250);timer=fn;return 1;},
    Source:{remove:()=>timer=null}};
const global = {get_pointer:()=>pointer,backend:{get_cursor_tracker:()=>tracker}};
layout.monitors=[{x:0,y:0},{x:-1600,y:30}];
const Main={actionMode:1,layoutManager:layout,sessionMode:Object.assign(new Signals(),{currentMode:'user'}),
    overview:Object.assign(new Signals(),{visible:false,shouldToggleByCornerOrButton:()=>true,show:()=>opened++})};
const corner=new Corner();
let toggle, writes=0;
const settings=Object.assign(new Signals(),{get_boolean:()=>enabled,set_boolean(key,value){
    writes++; enabled=value; this['changed::'+key](); return true;
}});
corner.start({addMenuItem:t=>toggle=t},settings);
const move = (x,y,buttons=0)=>{pointer=[x,y,buttons];tracker['position-invalidated']();};
const flush = ()=>{const fn=timer;timer=null;fn?.();};
move(0,0);move(2,1);flush();move(1,1);flush();
check(opened===1);
move(30,30);move(-1600,30);flush();check(opened===2);
move(0,0);move(40,40);flush();check(opened===2);
move(0,0);Main.overview.visible=true;flush();check(opened===2);
Main.overview.visible=false;
move(12,12);move(0,0,256);flush();check(opened===2);
layout.monitors[1].inFullscreen=true;move(-1600,31);flush();check(opened===2);
move(0,0);layout['monitors-changed']();flush();check(opened===2);
// Native pressure opened and closed the overview before the delayed fallback.
move(-30,80);move(0,0);Main.overview.showing();move(1,2);flush();check(opened===2);
move(12,12);move(1,1);Main.overview.animationInProgress=true;flush();check(opened===2);
Main.overview.animationInProgress=false;
move(12,12);move(1,1);Main.overview.visibleTarget=true;flush();check(opened===2);
Main.overview.visibleTarget=false;
move(12,12);move(1,1);Main.sessionMode.isLocked=true;Main.sessionMode.updated();
check(!tracker['position-invalidated']);Main.sessionMode.isLocked=false;Main.sessionMode.updated();
flush();check(opened===2);
move(0,0);layout['hot-corners-changed']();flush();check(opened===2);
move(0,0);enabled=false;settings['changed::corner-assist']();flush();
check(!toggle.state && !tracker['position-invalidated'] && !writes && opened===2);
enabled=true;settings['changed::corner-assist']();check(toggle.state && !writes);
native=false;corner.system['changed::enable-hot-corners']();check(!tracker['position-invalidated']);
native=true;corner.system['changed::enable-hot-corners']();
move(0,0);toggle.toggled(null,false);flush();check(opened===2 && !tracker['position-invalidated']);
toggle.toggled(null,true);move(0,0);corner.destroy();flush();
check(opened===2 && !tracker['position-invalidated'] && !layout['monitors-changed']);
check(writes===2 && !layout['hot-corners-changed'] && !Main.overview.showing &&
    !Main.sessionMode.updated && !settings['changed::corner-assist'] && !toggle.toggled);
corner.destroy();
"""
