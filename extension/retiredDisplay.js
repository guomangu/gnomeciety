import {TilingTopology} from './tilingTopology.js';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {parkWindows} from './parkWindows.js';
import {TilingGuard} from './tilingGuard.js';

// Mutter reuses logical monitor objects and can renumber them before emitting
// monitors-changing. Bind windows to connector names while the layout is stable.
export class RetiredDisplay {
    constructor() {
        this.manager = global.backend.get_monitor_manager();
        this.guard = new TilingGuard();
        this.tiling = new TilingTopology();
        this.indices = new Map();
        this.signals = [];
        this.connectors = new Map();
        this.owners = new WeakMap();
        this.frozen = null;
        const listen = (obj, signal, cb) => this.signals.push([obj, obj.connect(signal, cb)]);
        listen(global.display, 'window-created', (_d, win) => this.track(win, win.get_monitor()));
        listen(global.display, 'window-entered-monitor', (_d, index, win) => this.track(win, index));
        listen(this.manager, 'monitors-changing', () => {
            // This runs before MetaDisplay updates the windows. Ignore the
            // synthetic monitor transfers caused by that update.
            if (this.connectors.size && !this.frozen)
                this.frozen = this.snapshot();
        });
        listen(this.manager, 'monitors-changed', () => this.readMonitors());
        this.readMonitors();
    }

    readMonitors() {
        // Resolve synchronously after Mutter's monitors-changed-internal,
        // before a user action or another hotplug can supersede a D-Bus read.
        const logical = this.manager.get_logical_monitors();
        if (logical?.length)
            this.update(logical.map(m => ({
                names: m.get_monitors().map(output => output.get_connector()),
            })));
    }

    track(win, index) {
        if (this.frozen || !this.connectors.size)
            return;
        const name = this.connectors.get(index);
        if (name)
            this.owners.set(win, name);
        else
            this.owners.delete(win);
    }

    snapshot() {
        const rows = [];
        for (const win of global.display.list_all_windows()) {
            if (win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for() ||
                win.is_override_redirect() || win.is_skip_taskbar() || win.is_always_on_all_workspaces())
                continue;
            const workspace = win.get_workspace();
            if (workspace)
                rows.push({win, workspace, name: this.owners.get(win), minimized: win.minimized});
        }
        return rows;
    }

    update(outputs) {
        if (!outputs?.length || !this.manager)
            return;
        const indices = new Map();
        const present = new Set();
        const next = new Map();
        for (const {names} of outputs) {
            for (const name of names)
                present.add(name);
            // A mirror is not a separate desktop with its own residents.
            if (names.length !== 1)
                continue;
            const index = this.manager.get_monitor_for_connector(names[0]);
            if (index < 0)
                return;
            indices.set(names[0], index);
            if (/^Meta-\d+$/.test(names[0]))
                next.set(index, names[0]);
        }
        const aligned = indices.size === outputs.length &&
            this.tiling.changed(this.indices, indices);
        this.indices = indices;
        const removed = new Map();
        for (const name of this.connectors.values()) {
            if (!present.has(name))
                removed.set(name, []);
        }
        const before = this.frozen ?? (removed.size ? this.snapshot() : []);
        this.frozen = null;
        this.connectors = next;
        this.owners = new WeakMap();
        if (next.size) {
            for (const win of global.display.list_all_windows())
                this.track(win, win.get_monitor());
        }
        if (!removed.size)
            return;

        const live = new Set(global.display.list_all_windows());
        const assignments = new Map();
        const minimized = new Set();
        for (const {win, workspace, name, minimized: hidden} of before) {
            if (!live.has(win))
                continue;
            if (hidden)
                minimized.add(win);
            if (removed.has(name))
                removed.get(name).push(win);
            else if (!win.is_on_all_workspaces())
                assignments.set(win, workspace);
        }
        const context = {
            manager: global.workspace_manager,
            primary: global.display.get_primary_monitor(),
            normal: Meta.WindowType.NORMAL,
            timestamp: global.get_current_time(),
            onlyPrimary: Meta.prefs_get_workspaces_only_on_primary(),
            keepAlive: (workspace, ms) => Main.wm.keepWorkspaceAlive(workspace, ms),
            minimized,
        };
        for (const group of removed.values()) {
            if (!group.length)
                continue;
            const target = parkWindows(group, context);
            if (target) {
                for (const win of group) {
                    if (win.get_workspace() === target && !win.is_on_all_workspaces())
                        assignments.set(win, target);
                }
            }
        }
        // Even an empty output can cause the tiler to migrate other windows.
        this.guard.arm(assignments, minimized, !aligned);
    }

    destroy() {
        for (const [obj, id] of this.signals)
            obj.disconnect(id);
        this.signals.length = 0;
        this.manager = this.frozen = null;
        this.connectors.clear();
        this.tiling.destroy();
        this.guard.destroy();
    }
}
