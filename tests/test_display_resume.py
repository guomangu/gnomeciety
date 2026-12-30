"""Offline display restoration tests with real GJS, Mutter variant formats and simulated peers."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import test_placement
from dd import backend, core, display_link


class Resume(unittest.TestCase):
    def simulate(self, body):
        folder = Path(__file__).resolve().parent.parent / 'extension'
        controller = (folder / 'displayResume.js').read_text()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.js'
            path.write_text("import {profile, planProfile, keep} from '" +
                            (folder / 'layoutMemory.js').as_uri() + "';\n" + test_placement.MODEL +
                            '\n'.join(line for line in controller.splitlines()
                                      if not line.startswith('import ')) + '\n' + body)
            run = subprocess.run(['gjs', '-m', path], text=True, capture_output=True, timeout=8,
                                 env={'HOME': tmp, 'PATH': '/usr/bin'})
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_exact_and_partial_layout(self):
        self.simulate("""
const pin = name => name === 'Meta-2' ? 'b'.repeat(64) : 'a'.repeat(64);
const old = state();
const output = ['Meta-2','X','Y','Z'];
old[1].push([output, old[1][2][1], {}]);
old[2].push([2480,120,1,0,false,[output],{}]);
const before = profile(old, pin);
check(!/Meta-|Vendor|Product|current/.test(before.text), 'private');
let history = keep([], before);
check(keep(history,before).length === 1, 'deduplicated');
check(!planProfile(old, before, history), 'no writes');
const live = state();
live[1][2][0][0] = live[2][2][5][0][0] = 'Meta-2';
live[1][2][1][1][0] = 'fresh-mode';
live[2][2][1] = 0;
const partial = profile(live,pin);
const rows = planProfile(live, partial, history);
check(rows[2][0] === 1680 && rows[2][5][0][1] === 'fresh-mode', 'gap closed');
history = keep(history, partial);
check(!planProfile(live,partial,history), 'exact priority');
live[2][2][1] = 12;
live[2][0][4] = false;
live[2][2][4] = true;
const plan = planProfile(live,profile(live,pin),history);
check(plan[2][1] === 0 && plan[0][4] && !plan[2][4], 'primary and position');
check(!planProfile(live,profile(live,()=> 'c'.repeat(64)),history), 'foreign host');
live[1][2][1][1][5] = [2];
let refused = false;
try { planProfile(live,profile(live,pin),history); } catch { refused = true; }
check(refused, 'scale no longer supported');
live[2].pop();
live[2][0][4] = true;
check(profile(live,pin).displays.length === 2, 'physical only');
""")

    def test_peer_arrival_order_disconnect_and_reboot(self):
        self.simulate("""
const Main = {sessionMode:{currentMode:'user', isLocked:true}};
let time = 10, enabled = true;
const first = GLib.uuid_string_random();
let data = Array.from('abcde',id=>[id, id.repeat(64), first]);
const sessions = new Map(data.map(([id])=>[id, first]));
const online = new Set(['c','d','e']);
const calls = [];
const shell = {settings:{get_boolean:()=>enabled,connect(){},disconnect(){},
    get_value:()=>new GLib.Variant('a(sss)',data), set_value:(_,v)=>{data=v.deepUnpack();return true;}},
    screens:{observe(){},connectors:[],virtual:false,rdp:{get_boolean:()=>true,get_string:()=> 'extend'}},
    cancel:{is_cancelled:()=>false}};
const link = {shell,draw(){},targets:data,async connect(id,record) {
    calls.push(id);
    resume.requested(id,{pin:record.pin,session:sessions.get(id),state:'START_REQUESTED'},resume.connectors);
}};
const resume = new DisplayResume(link, async ([,id,pin]) => {
    if (!online.has(id)) throw Error('HOST_OFFLINE');
    return {pin,session:sessions.get(id)};
});
resume.now = () => time;
async function tick() { resume.tick(); await Promise.resolve(); await Promise.resolve(); }
await tick();
check(!calls.length, 'locked');
Main.sessionMode.isLocked=false;
for (let i=1; i<=3; i++) {
    await tick();
    check(calls.length === i,'one pending monitor');
    await tick();
    check(calls.length === i,'duplicate');
    resume.observe([...resume.connectors,'Meta-'+i]);
}
check(calls.join('')==='cde', '3/5');
online.add('a');online.add('b');
time += 61;
await tick();resume.observe([...resume.connectors,'Meta-4']);
await tick();resume.observe([...resume.connectors,'Meta-5']);
check(calls.length===5 && resume.active.size===5,'late');
resume.observe(resume.connectors.slice(2));
sessions.set('d',GLib.uuid_string_random());
time += 13;
await tick();
check(resume.records.has('c') && calls.join('')==='cdeabd','first close probe and reboot');
resume.observe([...resume.connectors,'Meta-72']);
check(shell.screens.peerKey('Meta-72') === 'd'.repeat(64), 'rebinding');
time += 31;
await tick();
check(!resume.records.has('c') && calls.join('')==='cdeabd','confirmed close without relaunch');
resume.observe([...resume.connectors,'Meta-99']);
check(!resume.canAdd('c'), 'unknown output');
resume.destroy();
""")

    def test_receiver_reboot_after_old_session_probe_and_ssh_outage(self):
        self.simulate(REBOOT + """
await tick(11);
check(!probes, 'premature probe');
await tick(1);
check(probes === 1 && data.length === 1 && !calls, 'old session still shutting down');
error = 'SSH_REFUSED';
await tick(30);
error = 'SESSION_LOCKED';
await tick(61);
check(probes === 3 && data.length === 1 && !calls, 'keep intent while booting');
error = null;
await tick(61);
check(data.length === 1 && !calls, 'interruption invalidates old close confirmation');
session = GLib.uuid_string_random();
await tick(31);
await tick(2);
check(calls === 1 && data[0][2] === old, 'one request pending monitor confirmation');
resume.observe(['Meta-9']);
await tick(120);
check(calls === 1 && data[0][2] === session && shell.screens.peerKey('Meta-9') === pin,
    'new session and output saved once');
resume.destroy();
""")

    def test_lock_pause_keeps_close_and_duplicate_guards(self):
        self.simulate(REBOOT + """
await tick(12);
await lockCycle();
await tick(31);
check(probes === 2 && data.length === 1 && !calls, 'no launch after local unlock');
session = GLib.uuid_string_random();
unknown = true;
await tick(31);
check(calls === 1 && data.length === 1, 'request lost after dispatch');
await lockCycle();
await tick(61);
check(calls === 1, 'never replay uncertain launch after unlock');
resume.destroy();
""")

    def test_forget_and_denial_stop_display_restore(self):
        for reason in ('forget', 'DENIED', 'HOST_KEY_CHANGED', 'IDENTITY_CHANGED'):
            with self.subTest(reason=reason):
                self.simulate(REBOOT + f"const reason = '{reason}';" + """
await tick(12);
session = GLib.uuid_string_random();
if (reason === 'forget') {
    time += 31;
    resume.tick();
    check(probes === 2, 'forget while probe pending');
    resume.forget('pc');
} else {
    error = reason;
}
await tick(31);
error = null;
await tick(120);
check(!calls && !data.length && !resume.records.size, 'must not revive a stopped profile');
resume.destroy();
""")

    def test_restore_contract(self):
        q = dict(v=1, op='display.connect', id='1234', restore=True)
        core.validate(q)
        for extra in [dict(restore=1), dict(restore=False), dict(password='no')]:
            with self.assertRaises(ValueError):
                core.validate(dict(q, **extra))
        with (patch.object(core, 'peer_permissions', return_value=['workspaces.list']),
              patch.object(core, 'once', side_effect=lambda peer, q, fn: fn()),
              patch.object(display_link, 'receive') as receive):
            backend._dispatch(q)
            receive.assert_called_once_with(restore=True)
            with self.assertRaises(ValueError):
                backend._dispatch(q, sync={})

    def test_changed_identity_before_network(self):
        with (patch.object(core, 'config', return_value={'hosts': {'pc': {'permissions':['workspaces.list']}}}),
              patch('dd.input_profiles.binding', return_value='a'*64),
              patch.object(backend, 'call') as send):
            with self.assertRaisesRegex(ValueError, 'IDENTITY_CHANGED'):
                display_link.probe('pc', 'b'*64)
            send.assert_not_called()

    def test_restore_requires_local_remmina_profile(self):
        with (patch.dict('os.environ', WAYLAND_DISPLAY='test'),
              patch('shutil.which', return_value='/usr/bin/remmina'),
              patch.object(display_link, 'destination', return_value='rdp://10.1.2.3'),
              patch('subprocess.Popen') as start):
            with self.assertRaisesRegex(ValueError, 'PROFILE_CHANGED'):
                display_link.start('10.1.2.3', saved_only=True)
            start.assert_not_called()


REBOOT = """
const Main = {sessionMode:{currentMode:'user', isLocked:false}};
const old = GLib.uuid_string_random(), pin = 'f'.repeat(64);
let data = [], session = old, time = 0, error = null, probes = 0, calls = 0, unknown = false;
const shell = {settings:{get_boolean:()=>true,connect(){},disconnect(){},
    get_value:()=>new GLib.Variant('a(sss)',data), set_value:(_,v)=>{data=v.deepUnpack();return true;}},
    screens:{serial:7,observe(){},connectors:[],virtual:false,
        rdp:{get_boolean:()=>true,get_string:()=> 'extend'}},cancel:{is_cancelled:()=>false}};
const link = {shell, draw(){}, targets:[['pc']], async connect(id,record) {
    check(id === 'pc' && record.pin === pin, 'wrong target');
    calls++;
    if (unknown) throw Error('UNKNOWN_OUTCOME');
    resume.requested(id,{pin,session,state:'START_REQUESTED'},resume.connectors);
}};
function load() {
    const ctrl = new DisplayResume(link, async args => {
        probes++;
        check(args.join() === ['display-probe','pc',pin].join(), 'probe without pin');
        if (error) throw Error(error);
        return {pin,session};
    });
    ctrl.now = () => time;
    return ctrl;
}
let resume = load();
async function tick(seconds) {
    time += seconds;
    resume.tick();
    await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
}
async function lockCycle() {
    Main.sessionMode.isLocked = shell.lockPause = true;
    resume.destroy();
    resume = load();
    const count = probes;
    await tick(60);
    check(probes === count, 'no probes while locked');
    Main.sessionMode.isLocked = shell.lockPause = false;
}
resume.requested('pc',{pin,session,state:'START_REQUESTED'},[]);
resume.observe(['Meta-0']);
resume.observe([]);
"""
