"""Exercise pointer confinement and release without sending desktop input."""
from pathlib import Path
import subprocess
import unittest


class GamePointerTest(unittest.TestCase):
    def test_release_and_scope(self):
        path = Path(__file__).resolve().parents[1] / 'extension/gamePointer.js'
        src = '\n'.join(line.removeprefix('export ') for line in path.read_text().splitlines()
                        if not line.startswith('import '))
        subprocess.run(['gjs','-c',src + SCENARIO],check=True,timeout=5)


SCENARIO = """
let count=0, enabled=true, cb, title='Steam';
const check = v=>{if (!v) throw new Error('unexpected confinement');};
const signal = {connect(){return 1;},disconnect(){}};
const win={...signal,get_title:()=>title,get_monitor:()=>0,get_transient_for:()=>null,
    get_frame_rect:()=>({x:1850,y:300,width:1400,height:900}),get_window_type:()=>0};
const global={display:{...signal,get_focus_window:()=>win}};
const Shell={ActionMode:{NORMAL:1}};
const Main={sessionMode:{...signal,currentMode:'user'},overview:{...signal,visible:false},
    layoutManager:{...signal,monitors:[{x:1920,y:312,width:1366,height:768}]},
    wm:{addKeybinding(k,s,f,m,call){cb=call;return 1;},removeKeybinding(){cb=null;}}};
const Meta={WindowType:{NORMAL:0}, KeyBindingFlags:{NONE:0},KeyBindingAction:{NONE:0},
    BarrierDirection:{NEGATIVE_X:1,POSITIVE_X:2,NEGATIVE_Y:4,POSITIVE_Y:8},
    Barrier:class {constructor(r){
        check(r.x1>=1920 && r.x2<=3285 && r.y1>=312 && r.y2<=1079);
        count++;
    } destroy(){count--;}}};
const p=new GamePointer({...signal,get_boolean:()=>enabled,set_boolean:(k,v)=>{enabled=v;p.sync();}},
    candidate => candidate.get_title() === 'Other Game');
check(count===0);
title='Other Game';
p.sync();check(count===4);
p.sync();check(count===4);
Main.overview.visible=true;p.sync();check(!count&&!cb);
Main.overview.visible=false;p.sync();check(count===4);
cb();check(!count&&!enabled&&!cb);
enabled=true;p.sync();title='Steam';p.sync();check(!count);
title='Other Game';p.sync();p.destroy();check(!count&&!cb);
"""
