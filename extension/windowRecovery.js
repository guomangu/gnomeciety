import {managesOwnFrame} from './windowFit.js';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {recoveryGeometry} from './recoveryGeometry.js';

// A single check after Mutter and the tiler have settled. Never listen to
// size-changed or position-changed: our own configure must not start a loop.
export class WindowRecovery {
    constructor(settings) {
        this.settings = settings;
        this.outputs = [];
        this.timers = new Map();
        this.signals = [];
    }

    update(outputs) {
        if (this.outputs.length && this.outputs.length === outputs.length &&
            this.outputs.every((a, i) => ['x', 'y', 'width', 'height', 'virtual'].every(k =>
                a[k] === outputs[i][k]) && outputs[i].names.length === 1))
            return;
        this.clear();
        if (outputs.length < 2 || outputs.some(o => o.names.length !== 1) || !outputs.some(o => o.virtual))
            return;
        this.outputs = outputs;
        const listen = (obj, signal, cb) => this.signals.push([obj, obj.connect(signal, cb)]);
        listen(global.display, 'grab-op-begin', (_d, win) => {
            this.drag = {win, monitor: win?.get_monitor()};
            this.cancel();
        });
        listen(global.display, 'grab-op-end', (_d, win, op) => {
            const start = this.drag;
            this.drag = null;
            if (!win || ![Meta.GrabOp.MOVING, Meta.GrabOp.MOVING_UNCONSTRAINED,
                Meta.GrabOp.KEYBOARD_MOVING].includes(op))
                return;
            const monitor = win.get_monitor();
            const moved = start?.win === win && start.monitor >= 0 && start.monitor !== monitor;
            this.schedule(win, 420, moved ? monitor : null);
        });
        listen(global.window_manager, 'map', (_wm, actor) => this.schedule(actor.meta_window, 750));
        listen(Main.overview, 'window-drag-end', (_overview, win) => this.schedule(win, 550));
        for (const win of this.windows())
            this.schedule(win, 2250);
    }

    windows() {
        return global.display.get_tab_list(Meta.TabList.NORMAL, global.workspace_manager.get_active_workspace());
    }

    schedule(win, delay = 420, preferred = null) {
        if (!win || this.drag || !this.outputs.length || !this.settings.get_boolean('recover-titlebars') ||
            win.get_window_type() !== Meta.WindowType.NORMAL)
            return;
        if (this.timers.has(win))
            GLib.Source.remove(this.timers.get(win));
        this.timers.set(win, GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
            this.timers.delete(win);
            if (this.settings.get_boolean('recover-titlebars') && !Main.overview.visible)
                this.recover(win, preferred);
            return GLib.SOURCE_REMOVE;
        }));
    }

    target(win, preferred = null) {
        if (!win || this.drag || !this.outputs.length || !this.windows().includes(win) || managesOwnFrame(win) ||
            win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for() ||
            win.minimized || win.is_skip_taskbar() || win.is_fullscreen() || win.get_maximize_flags() ||
            win.get_tile_match() || !win.allows_move())
            return null;
        const monitors = Main.layoutManager.monitors;
        if (monitors.length !== this.outputs.length)
            return null;
        const rects = [];
        for (const monitor of monitors) {
            const {index, x, y, width, height} = monitor;
            const output = this.outputs.find(o => o.x === x && o.y === y &&
                o.width === width && o.height === height);
            if (!output)
                return null;
            rects.push({index, x, y, width, height, virtual: output.virtual,
                area: win.get_work_area_for_monitor(index)});
        }
        const frame = win.get_frame_rect();
        // A delayed placement by a tiler may already have changed the destination.
        if (preferred !== null && win.get_monitor() !== preferred)
            return null;
        const dest = recoveryGeometry(frame, rects, preferred);
        if (!dest)
            return null;
        const resize = dest.width !== frame.width || dest.height !== frame.height;
        if (resize) {
            if (!win.allows_resize())
                return null;
            const [known, minWidth, minHeight] = win.get_min_size();
            if (known && (minWidth > dest.width || minHeight > dest.height))
                return null;
        }
        return {...dest, resize};
    }

    recover(win, preferred = null) {
        const dest = this.target(win, preferred);
        if (!dest)
            return;
        if (dest.resize)
            win.move_resize_frame(false, dest.x, dest.y, dest.width, dest.height);
        else
            win.move_frame(false, dest.x, dest.y);
    }

    cancel() {
        for (const id of this.timers.values())
            GLib.Source.remove(id);
        this.timers.clear();
    }

    clear() {
        this.cancel();
        for (const [object, id] of this.signals)
            object.disconnect(id);
        this.signals = [];
        this.outputs = [];
        this.drag = null;
    }
}
