import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';

const tiler = 'o-tiling@oliwebd.github.com';

function active() {
    return Main.extensionManager.lookup(tiler)?.state === ExtensionState.ACTIVE &&
        Main.sessionMode.currentMode === 'user' && !Main.sessionMode.isLocked;
}

// O-Tiling 2.13 migrates whole trees 2 s after a display change, in 500 ms
// steps. Let that queue drain before asking Mutter for one final correction.
// Keep workspace objects, never numerical indices that can be reused.
export class TilingGuard {
    signals = [];
    timers = new Set();

    arm(assignments, minimized = new Set(), migrate = true) {
        this.destroy();
        if (!assignments.size || !active())
            return;
        const windows = new Map();
        const listen = (obj, event, cb) => this.signals.push([obj, obj.connect(event, cb)]);
        const later = (ms, fn) => {
            const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
                this.timers.delete(id);
                if (active())
                    fn();
                else
                    this.destroy();
                return GLib.SOURCE_REMOVE;
            });
            this.timers.add(id);
        };
        const release = (_source, win) => {
            if (!windows.delete(win))
                return;
            for (const [obj, id] of this.signals) {
                if (obj === win)
                    obj.disconnect(id);
            }
            this.signals = this.signals.filter(([obj]) => obj !== win);
            if (!windows.size)
                this.destroy();
        };
        const ready = GLib.get_monotonic_time() + 1800000;
        for (const [win, workspace] of assignments) {
            if (!migrate && !minimized.has(win))
                continue;
            if (!workspace || win.get_workspace() !== workspace || win.is_on_all_workspaces())
                continue;
            windows.set(win, {workspace, monitor: win.get_monitor(), time: win.get_user_time()});
            listen(win, 'unmanaged', () => release(null, win));
            listen(win, 'workspace-changed', () => {
                // A user move before migration, a shortcut or an overview
                // drag wins. The tiler's migrations are timer driven.
                if (GLib.get_monotonic_time() < ready || Clutter.get_current_event?.())
                    release(null, win);
            });
        }
        if (!windows.size)
            return;
        const delay = Math.min(20000, 3000 + 500 * windows.size);
        if (migrate) {
            for (const ws of new Set(Array.from(windows.values(), w => w.workspace)))
                Main.wm.keepWorkspaceAlive(ws, delay + 500);
        }
        listen(global.display, 'grab-op-begin', release);
        listen(Main.overview, 'window-drag-begin', release);
        listen(Main.extensionManager, 'extension-state-changed', (_manager, extension) => {
            if (extension.uuid === tiler && !active())
                this.destroy();
        });
        const reconcile = restore => {
            for (const [win, {workspace, monitor, time}] of windows) {
                if (win.get_monitor() !== monitor || win.get_user_time() !== time ||
                    win.is_on_all_workspaces() || !win.get_workspace() ||
                    workspace.index() < 0 ||
                    global.workspace_manager.get_workspace_by_index(workspace.index()) !== workspace) {
                    release(null, win);
                    continue;
                }
                if (restore && win.get_workspace() !== workspace)
                    win.change_workspace(workspace);
                if (minimized.has(win) && !win.minimized && win.get_workspace() === workspace &&
                    global.display.focus_window !== win && win.can_minimize())
                    win.minimize();
            }
        };
        // O-Tiling also unminimizes on workspace-changed, asynchronously.
        later(250, () => {
            reconcile(false);
            if (!migrate)
                this.destroy();
        });
        if (!migrate)
            return;
        later(delay, () => {
            reconcile(true);
            if (!windows.size)
                return;
            later(250, () => {
                reconcile(false);
                this.destroy();
            });
        });
    }

    destroy() {
        for (const id of this.timers)
            GLib.Source.remove(id);
        this.timers.clear();
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
    }
}
