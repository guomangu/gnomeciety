// Disposable Shell only. Monitor 0 simulates the primary laptop panel.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import Meta from 'gi://Meta';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {RetiredDisplay} from './retiredDisplay.js';

const sleep = ms => new Promise(done => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
    done();
    return GLib.SOURCE_REMOVE;
}));
const check = (ok, message) => { if (!ok) throw new Error(message); };
const flag = name => GLib.file_set_contents(GLib.get_home_dir() + '/' + name, 'ok');
const wm = global.workspace_manager;
const dell = GLib.getenv('DD_WINDOWS') === '--dell';

// Watch the full migration, including O-Tiling's delayed workspace changes.
// A final snapshot alone would miss a wrong move followed by a correction.
function watchLocal(cycle, residents, incoming, errors) {
    const signals = [];
    const listen = (obj, name, callback) => signals.push([obj, obj.connect(name, callback)]);
    const fail = message => {
        console.error(cycle, message);
        errors.push(message);
    };
    const active = wm.get_active_workspace();
    listen(wm, 'active-workspace-changed', () => {
        if (wm.get_active_workspace() !== active)
            fail('active workspace changed');
    });
    const started = new Map();
    for (const win of [...residents, ...incoming]) {
        const title = win.get_title();
        const space = win.get_workspace();
        const monitor = win.get_monitor();
        listen(win, 'unmanaged', () => fail(title + ' lost'));
        listen(win, 'workspace-changed', () => {
            const now = win.get_workspace();
            console.log('MOVE', title, now?.index(), win.get_monitor());
            if (residents.includes(win)) {
                if (!win.is_on_all_workspaces() && now !== space)
                    fail(title + ' moved to another workspace');
            } else if (started.has(win) && now !== started.get(win)) {
                fail(title + ' moved again after parking');
            } else if (now && now !== active && !win.is_on_all_workspaces()) {
                started.set(win, now);
            }
        });
        if (residents.includes(win)) {
            listen(global.display, 'window-entered-monitor', (_display, index, moved) => {
                if (moved === win && index !== monitor)
                    fail(title + ' moved to another monitor');
            });
        }
    }
    return () => signals.forEach(([obj, id]) => obj.disconnect(id));
}
const gtk = `import gi
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,GLib
Gtk.init()
import sys
win = Gtk.Window(title=sys.argv[1])
win.set_default_size(350,260)
win.present()
GLib.MainLoop().run()`;

async function window(name) {
    Gio.Subprocess.new(['/usr/bin/python3', '-c', gtk, name], Gio.SubprocessFlags.NONE);
    for (let i = 0; i < 60; i++) {
        await sleep(80);
        const win = global.get_window_actors().map(a => a.meta_window).find(w => w?.get_title() === name);
        if (win)
            return win;
    }
    throw Error('missing ' + name);
}

export default class Windows extends Extension {
    enable() {
        if (!GLib.get_home_dir().startsWith('/tmp/dd-rdp.') || GLib.getenv('DD_HOME') !== GLib.get_home_dir())
            return;
        this.tracker = new RetiredDisplay();
        this.exercise().catch(error => {
            console.error(error);
            flag('failed');
        });
    }
    async exercise() {
        await sleep(1700);
        Main.overview.hide();
        await sleep(450);
        if (dell || GLib.getenv('DD_WINDOWS') === '--tiler') {
            const tiler = Main.extensionManager.lookup('o-tiling@oliwebd.github.com');
            const {ext} = await import(tiler.dir.get_child('extension.js').get_uri());
            check(ext?.auto_tiler, 'O-Tiling inactive');
            this.tiler = ext;
        }
        console.log('PREFS', Meta.prefs_get_dynamic_workspaces(), Meta.prefs_get_workspaces_only_on_primary());
        const local = await window('local-first');
        await sleep(700);
        const other = await window('local-second');
        await sleep(700);
        other.change_workspace(wm.get_workspace_by_index(1));
        await sleep(850);
        const errors = [];
        const residents = [local, other];
        if (dell) {
            check(Meta.prefs_get_dynamic_workspaces() && Meta.prefs_get_workspaces_only_on_primary(),
                'Dell requires dynamic workspaces on primary');
            check(Main.layoutManager.monitors.length === 2 && global.display.get_primary_monitor() === 0,
                'expected two local monitors');
            const secondary = await window('secondary');
            await sleep(600);
            secondary.move_to_monitor(1);
            await sleep(1400);
            residents.push(secondary);
        }
        const remote = dell ? 2 : 1;
        flag('ready');
        for (const cycle of ['empty', 'occupied']) {
            while (Main.layoutManager.monitors.length !== remote + 1)
                await sleep(80);
            await sleep(dell ? 5300 : 3600);
            const incoming = [];
            if (cycle === 'occupied') {
                for (const name of ['incoming-one', 'incoming-two']) {
                    const app = await window(name);
                    await sleep(600);
                    incoming.push(app);
                    if (!dell) {
                        app.move_to_monitor(remote);
                        await sleep(1200);
                        check(app.get_monitor() === remote, 'cannot place window');
                    }
                }
                if (dell) {
                    for (const app of incoming)
                        app.move_to_monitor(remote);
                    await sleep(1500);
                    console.log('SETUP', ...[...residents, ...incoming].map(w => w.get_monitor()));
                }
                check(incoming.every(win => win.get_monitor() === remote), 'lost second window');
            }
            const otherSpace = other.get_workspace();
            check(otherSpace !== local.get_workspace(), 'test requires distinct existing workspaces');
            const before = Array.from({length: wm.n_workspaces}, (_, i) => wm.get_workspace_by_index(i));
            const active = wm.get_active_workspace();
            const origin = local.get_workspace();
            if (dell)
                check(residents[2].get_monitor() === 1, 'secondary moved before removal');
            const stop = dell ? watchLocal(cycle, residents, incoming, errors) : null;
            flag(cycle + '-ready');
            while (Main.layoutManager.monitors.length !== remote)
                await sleep(80);
            await sleep(dell ? 7600 : 6200);
            stop?.();
            if (dell)
                check(residents[2].get_monitor() === 1, 'secondary displaced');
            const parked = incoming[0]?.get_workspace();
            console.log('CHECK', cycle, before.length, wm.n_workspaces, 'local', origin.index(),
                local.get_workspace()?.index(), 'incoming', parked?.index(), 'active', wm.get_active_workspace_index());
            if (this.tiler) {
                const seen = new Set();
                const forest = this.tiler.auto_tiler.forest;
                for (const fork of forest.forks.values()) {
                    if (!fork.is_toplevel)
                        continue;
                    for (const n of forest.iter(fork.entity)) {
                        if (n.inner.kind !== 2)
                            continue;
                        const w = this.tiler.windows.get(n.inner.entity)?.meta;
                        check(!seen.has(w), 'duplicate tile');
                        seen.add(w);
                        console.log('TILE', fork.monitor, fork.workspace, w?.get_title(), w?.get_workspace()?.index());
                        check(w && fork.monitor === w.get_monitor() &&
                            ((dell && w.is_on_all_workspaces()) || fork.workspace === w.get_workspace().index()),
                            'phantom tile');
                    }
                }
                check([...residents, ...incoming].every(w => seen.has(w)), 'missing tiled window');
            }
            check(other.get_workspace() === otherSpace, 'other desktop changed');
            check(local.get_workspace() === origin && wm.get_active_workspace() === active, 'local changed');
            if (!incoming.length)
                check(before.length === wm.n_workspaces, 'empty removal changed workspace count');
            else
                check(parked && parked !== origin && parked !== active && parked !== otherSpace &&
                    incoming.every(w => w.get_workspace() === parked) &&
                    wm.n_workspaces === before.length + 1, 'not parked together');
            if (cycle === 'occupied' && this.tiler) {
                // A stale empty tile can pass the identity check. Exercise a
                // fresh app on the unused trailing workspace as a user would.
                const empty = wm.get_workspace_by_index(wm.n_workspaces - 1);
                check(empty !== parked, 'no empty trailing workspace');
                empty.activate(global.get_current_time());
                await sleep(700);
                const probe = await window('empty-desktop-probe');
                await sleep(1500);
                const area = empty.get_work_area_for_monitor(0);
                const frame = probe.get_frame_rect();
                console.log('EMPTY TILE', frame.width, frame.height, area.width, area.height);
                check(probe.get_workspace() === empty && frame.width > area.width * 0.75 &&
                    frame.height > area.height * 0.75, 'space reserved for phantom window');
            }
            if (cycle === 'occupied')
                check(!errors.length, errors.join(', '));
            flag(cycle + '-checked');
        }
    }
    disable() {
        this.tracker?.destroy();
        this.tracker = null;
    }
}
