import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import {workspaceActions} from './screens.js';
import {Corner} from './corner.js';

const home = GLib.get_home_dir();
const now = () => GLib.get_monotonic_time();

function check(ok, message) {
    if (!ok)
        throw Error(message);
}

export default class OverviewLab extends Extension {
    enable() {
        if (GLib.getenv('DD_OVERVIEW') !== home || !home.startsWith('/tmp/dd-overview.') ||
            GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-ddoverview' ||
            GLib.getenv('GSETTINGS_BACKEND') !== 'keyfile')
            return;
        this.clients = [];
        this.run().finally(() => this.cleanup()).then(() => {
            console.log('OVERVIEW PASS');
            GLib.file_set_contents(home + '/result', 'PASS');
        }).catch(error => {
            console.error('OVERVIEW', error, error.stack);
            GLib.file_set_contents(home + '/result', 'FAIL');
        });
    }

    sleep(ms) {
        return new Promise(resolve => {
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
                this.timer = 0;
                resolve();
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    async move(x, y) {
        this.mouse.notify_absolute_motion(now(), x - 1, y - 1);
        await this.sleep(180);
        this.mouse.notify_absolute_motion(now(), x, y);
        await this.sleep(150);
        let [px, py] = global.get_pointer();
        if (Math.abs(px - x) > 2 || Math.abs(py - y) > 2) {
            this.mouse.notify_absolute_motion(now(), x, y);
            await this.sleep(350);
            [px, py] = global.get_pointer();
        }
        check(Math.abs(px - x) <= 2 && Math.abs(py - y) <= 2, 'pointer missed target');
        return global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, px, py);
    }

    async addWindow(monitor, workspace) {
        const name = 'm' + monitor + 'w' + workspace;
        const gtk = `import gi,sys
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,GLib
Gtk.init()
win = Gtk.Window(title=sys.argv[1])
win.set_default_size(350,260)
win.present()
GLib.MainLoop().run()`;
        this.clients.push(Gio.Subprocess.new(['/usr/bin/python3', '-c', gtk, name],
            Gio.SubprocessFlags.NONE));
        for (let i = 0; i < 60; i++) {
            await this.sleep(80);
            const win = global.get_window_actors().map(a => a.meta_window)
                .find(w => w?.get_title() === name);
            if (!win)
                continue;
            await this.sleep(200);
            win.move_to_monitor(monitor);
            await this.sleep(200);
            if (!win.is_on_all_workspaces())
                win.change_workspace(global.workspace_manager.get_workspace_by_index(workspace));
            await this.sleep(180);
            return {name, win, monitor, workspace};
        }
        throw Error('GTK client missing: ' + name);
    }

    snapshot(label) {
        const active = global.workspace_manager.get_active_workspace_index();
        const current = global.display.get_current_monitor();
        const windows = this.windows.map(({win, name}) => {
            const monitor = win.get_monitor();
            const sticky = win.is_on_all_workspaces();
            const workspace = win.get_workspace()?.index();
            return {name, monitor, workspace, sticky};
        });
        console.log('OVERVIEW META', label, 'active', active, 'pointer', current,
            windows.map(w => w.name + '=' + w.monitor + '/' + w.workspace + (w.sticky ? '*' : '')).join(' '));
        return {active, current, windows};
    }

    inspect() {
        const controls = Main.overview._overview.controls;
        const views = controls._workspacesDisplay._workspacesViews;
        check(views.length === 2, 'unexpected monitor views');
        const problems = [];
        for (const [index, root] of views.entries()) {
            const secondary = index === this.secondary.index;
            const view = secondary ? root._workspacesView : root;
            const spaces = view._workspaces ?? [view._workspace];
            const box = secondary ? root._thumbnails : controls._thumbnailsBox;
            const thumbnails = box?._thumbnails ?? [];
            const single = secondary && this.primaryOnly;
            console.log('OVERVIEW MONITOR', index, 'views', spaces.length, 'thumbnails', thumbnails.length,
                'visible', box?.visible, 'mapped', box?.mapped, 'opacity', box?.opacity);
            if (spaces.length !== (single ? 1 : 2))
                problems.push('workspace count ' + index);
            if (!single && thumbnails.length !== 2)
                problems.push('thumbnail count ' + index);
            for (const [type, items] of [['preview', spaces], ['thumbnail', thumbnails]]) {
                for (const [pos, item] of items.entries()) {
                    const ws = item.metaWorkspace;
                    const expected = this.windows.filter(({win}) => win.get_monitor() === index &&
                        (!ws || win.located_on_workspace(ws))).map(({name}) => name).sort();
                    const monitor = item.monitorIndex ?? item._monitorIndex;
                    check(Number.isInteger(monitor) && Array.isArray(item._windows),
                        'unsupported ' + type + ' metadata on monitor ' + index);
                    const actual = item._windows.map(actor => this.windows.find(
                        ({win}) => win === actor.metaWindow)?.name ?? '?').sort();
                    console.log('OVERVIEW', type, index, ws?.index(), actual.join(), 'expected',
                        expected.join(), 'mapped', item.mapped, 'label', Boolean(item._wsLabel),
                        'close', Boolean(item._closeButton));
                    if (monitor !== index || (ws ? ws.index() !== pos : !single) ||
                        actual.join() !== expected.join())
                        problems.push(type + ' ' + index + '/' + pos);
                }
            }
        }
        check(!problems.length, 'overview mismatches: ' + problems.join(', '));
    }

    async run() {
        await this.sleep(4500);
        Main.overview.hide();
        await this.sleep(700);
        const manager = global.workspace_manager;
        check(Main.layoutManager.monitors.length === 2 && manager.n_workspaces === 2,
            'expected two monitors and two workspaces');
        this.primaryOnly = GLib.getenv('DD_PRIMARY') === 'true';
        check(Meta.prefs_get_workspaces_only_on_primary() === this.primaryOnly, 'workspace policy');
        if (GLib.getenv('DD_VSHELL') === '1') {
            const vs = Main.extensionManager.lookup('vertical-workspaces@G-dH.github.com');
            check(vs?.state === ExtensionState.ACTIVE && vs.metadata.version === 125, 'V-Shell 125 required');
        }
        if (GLib.getenv('DD_REPAIR') === '1') {
            const mutter = new Gio.Settings({schema_id: 'org.gnome.mutter'});
            const vs = Extension.lookupByUUID('vertical-workspaces@G-dH.github.com').getSettings();
            const actions = [];
            workspaceActions({addAction: (_, run) => actions.push(run), addMenuItem: item => item.destroy()}, mutter);
            check(actions.length === 3 && vs.get_int('ws-switcher-mode') === 1, 'unexpected menu');
            for (const action of actions) {
                action();
                await this.sleep(600);
            }
            check(!Meta.prefs_get_workspaces_only_on_primary() && vs.get_int('ws-switcher-mode') === 0 &&
                !vs.get_boolean('show-wst-labels-on-hover'), 'settings not applied');
            this.primaryOnly = false;
        }
        this.secondary = Main.layoutManager.monitors.find(m => m.index !== Main.layoutManager.primaryIndex);
        const {index, x, y} = this.secondary;
        this.windows = [];
        for (const monitor of Main.layoutManager.monitors) {
            for (const workspace of [0, 1])
                this.windows.push(await this.addWindow(monitor.index, workspace));
        }
        const seat = global.stage.get_context().get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.corner = new Corner();
        const settings = {
            get_boolean: () => true,
            connect(signal) {
                check(signal === 'changed::corner-assist', 'unexpected corner setting');
                return 1;
            },
            disconnect(id) { check(id === 1, 'unexpected corner signal'); },
        };
        this.corner.start({addMenuItem: item => { this.toggle = item; }}, settings);
        await this.move(x + 140, y + 130);
        const before = this.snapshot('before');
        for (const [i, w] of before.windows.entries()) {
            const target = this.windows[i];
            check(w.monitor === target.monitor && w.sticky === (this.primaryOnly && w.monitor === index) &&
                (w.sticky || w.workspace === target.workspace), 'invalid fixture ' + w.name);
        }
        if (GLib.getenv('DD_NATIVE') === '1')
            Main.overview.show();
        else
            await this.move(x + 2, y + 2);
        await this.sleep(1600);
        const opened = this.snapshot('open');
        check(Main.overview.visible && opened.active === before.active && opened.current === index &&
            JSON.stringify(opened.windows) === JSON.stringify(before.windows), 'overview failed or moved windows');
        this.inspect();
        const target = 1 - before.active;
        await this.move(x + 160, y + 140);
        check(global.display.get_current_monitor() === index, 'pointer left secondary');
        Main.wm.actionMoveWorkspace(manager.get_workspace_by_index(target));
        await this.sleep(1400);
        const after = this.snapshot('switched');
        const isolated = GLib.getenv('DD_ISOLATE') === '1' && GLib.getenv('DD_REPAIR') !== '1';
        check(after.active === (isolated ? before.active : target), 'unexpected active workspace');
        for (const [i, w] of after.windows.entries()) {
            const original = before.windows[i];
            const rotated = isolated && !original.sticky && original.monitor === index;
            check(w.monitor === original.monitor && w.sticky === original.sticky &&
                (w.sticky || w.workspace === (rotated ? 1 - original.workspace : original.workspace)),
                'unexpected reassignment ' + w.name);
        }
        if (isolated)
            console.log('OVERVIEW DIAG V-Shell kept active workspace',
                this.primaryOnly ? 'sticky secondary residents' : 'rotated secondary residents');
    }

    cleanup() {
        this.corner?.destroy();
        this.toggle?.destroy();
        this.corner = this.toggle = this.mouse = null;
        for (const client of this.clients?.splice(0) ?? [])
            client.force_exit();
    }

    disable() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.cleanup();
    }
}
