"""GNOME overview lifecycle and Mutter snapshots without a live session."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class DesktopTests(unittest.TestCase):
    def run_module(self, name, scenario):
        source = Path(__file__).resolve().parents[1] / "extension" / name
        body = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory() as root:
            module = Path(root) / "test.js"
            module.write_text("const _ = s => s;\n" + body + "\n" + scenario)
            result = subprocess.run(["gjs", "-m", module], capture_output=True,
                                    timeout=5, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_monitor_geometry(self):
        self.run_module("displays.js", """
import GLib from 'gi://GLib';
const virtual = ['Meta-0', '', '', ''];
const local = ['eDP-1', '', '', ''];
const mode = ['id', 1920, 1080, 60, 1, [1,2], {'is-current': new GLib.Variant('b', true)}];
const snapshot = kind => new GLib.Variant('(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})',
    [9, [[virtual, [mode], {}], [local, [mode], {}]],
    [[0,0,2,1,false,[virtual],{}], [540,0,1,0,true,[local],{}]],
    {'layout-mode': new GLib.Variant('u',kind)}]).deepUnpack();
const [v, l] = layout(snapshot(1));
if (v.width !== 540 || v.height !== 960 || !v.virtual || l.virtual || l.x !== 540)
    throw Error('scale, orientation or connector');
const mirror = snapshot(2);
mirror[2][0][5].push(local);
if (layout(mirror)[0].names.length !== 2 || layout(mirror)[0].width !== 1080)
    throw Error('mirror or physical scale');
mirror[1] = [];
if (layout(mirror).length) throw Error('removed output');
""")

    def test_selection(self):
        self.run_module("activities.js", """
class Actor {
    children = [];
    clutter_text = {};
    constructor(props) { Object.assign(this, props); }
    set_policy() {}
    set_child() {}
    set_position() {}
    set_size() {}
    add_child(x) { this.children.push(x); }
    destroy_all_children() { this.children = []; }
    hide() { this.visible = false; }
    show() { this.visible = true; }
    destroy() { this.dead = true; }
    connect(id, fn) { this[id] = fn; return id; }
    disconnect(id) { delete this[id]; }
}
const St = {BoxLayout: Actor, ScrollView: Actor, Button: Actor, Label: Actor,
    ThemeContext: {get_for_stage: () => ({scale_factor: 1})}, PolicyType: {}};
const Clutter = {Orientation: {}}, global = {};
let idle, opened = 0;
const GLib = {idle_add: (_, fn) => { idle = fn; return 1; }};
const Main = {overview: new Actor({visible:true}), layoutManager: new Actor({
    overviewGroup:new Actor(), primaryMonitor:{x:0,y:0,width:1600,height:900}})};
const entry = {id:'acer',name:'Acer',activate:true,
    data:{session:'first',cards:[['a','A',true,0],['b','B',false,3]]}};
const shell = {mode:{state:true},auto:{entries:new Map([['acer',entry]])},
    button:{menu:{open:()=>opened++}},refresh(){},pollImports(){},endPoll(){}};
const view = new Activities(shell, s=>s);
const data = entry.data;
entry.data = null;
entry.loading = true;
shell.accessMessage = code => code;
Main.overview.showing();
if (!view.list.children[0].text.includes('Connexion')) throw Error('loading');
entry.loading = false;
entry.error = 'HOST_OFFLINE';
view.draw();
if (view.list.children.length !== 1 || !view.list.children[0].text.includes('HOST_OFFLINE') ||
    view.list.children[0].clicked) throw Error('offline');
entry.data = data;
Main.overview.showing();
if (!view.scroll.visible || view.list.children[1].reactive) throw Error('active');
view.list.children[2].clicked();
entry.data.session = 'new';
Main.overview.hidden();
idle();
if (opened) throw Error('expired session');
Main.overview.show();
Main.overview.showing();
view.list.children[2].clicked();
Main.overview.hidden();
idle();
if (opened !== 1 || shell.reveal.join('/') !== 'acer/new/b') throw Error('confirmation');
entry.activate = false;
Main.overview.show();
view.draw();
if (view.list.children[2].reactive) throw Error('read only');
view.clear();
view.destroy();
if (!view.scroll.dead || Main.overview.showing || Main.overview.hidden) throw Error('cleanup');
""")
