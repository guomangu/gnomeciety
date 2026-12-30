import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {fitFrame} from './windowFit.js';

function candidate(win) {
    if (win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for() ||
        win.minimized || win.is_fullscreen() || win.is_override_redirect())
        return false;
    // Electron includes its profile directory in the X11 instance. Match
    // the application identity independently of the user's profile path.
    const instance = win.get_wm_class_instance();
    return win.get_client_type() === Meta.WindowClientType.X11
        ? win.get_wm_class() === 'Chatgpt' && instance?.startsWith('chatgpt (') && instance.endsWith(')')
        : win.get_wm_class() === 'chatgpt' && instance === 'chatgpt';
}

function primary() {
    const i = global.display.get_primary_monitor();
    const monitor = Main.layoutManager.monitors[i];
    if (!monitor)
        return null;
    const manager = global.backend.get_monitor_manager();
    const logical = manager.get_logical_monitors().find(m => m.get_number() === i);
    const outputs = logical?.get_monitors();
    if (outputs?.length !== 1)
        return null;
    const {x, y, width, height} = monitor;
    return {i, name: outputs[0].get_connector(), x, y, width, height,
        scale: Math.ceil(Math.max(...Main.layoutManager.monitors.map(m =>
            global.display.get_monitor_scale(m.index))))};
}

// Correct only the signature of a stale X11 pixel size. A normal tile change,
// zoom or a new work area must not trigger an unsolicited resize.
export function restoreFrame(before, after, frame, live, area) {
    if (!before || !after || before.name !== after.name ||
        before.width !== after.width || before.height !== after.height ||
        before.scale === after.scale || !(before.scale > 0 && after.scale > 0))
        return null;
    if (!['width', 'height'].every(key => Math.abs(
        frame[key] * before.scale - live[key] * after.scale) <= 3))
        return null;
    const preferred = {x: after.x + frame.x - before.x, y: after.y + frame.y - before.y,
        width: frame.width, height: frame.height};
    return fitFrame(preferred, area) ?? preferred;
}

// Recompute the optional effect with its owner's own geometry code. Never
// change the blur preference, hide actors or clip the compositor surface.
function repaint(win) {
    const actor = win.get_compositor_private();
    if (!actor)
        return;
    actor.queue_redraw();
    if (!win.blur_actor)
        return;
    const blur = Main.extensionManager.lookup('blur-my-shell@aunetx');
    const owner = blur?.stateObj?._applications_blur;
    if (blur?.metadata?.version === 81 && blur.state === ExtensionState.ACTIVE &&
        owner?.meta_windows?.has(win))
        owner.update_size?.(win);
}

export class ChatWindowScale {
    pending = new Map();
    signals = [];

    constructor() {
        this.output = primary();
        const manager = global.backend.get_monitor_manager();
        const listen = (obj, name, fn) => this.signals.push([obj, obj.connect(name, fn)]);
        listen(manager, 'monitors-changing', () => {
            const before = this.output;
            if (!before)
                return;
            for (const win of global.display.list_all_windows()) {
                if (win.get_monitor() !== before.i || !candidate(win) || this.pending.has(win))
                    continue;
                this.pending.set(win, {before, frame: win.get_frame_rect(), time: win.get_user_time(),
                    workspace: win.get_workspace(), maximized: win.get_maximize_flags()});
            }
        });
        listen(manager, 'monitors-changed', () => {
            this.output = primary();
            if (this.timer)
                GLib.Source.remove(this.timer);
            this.timer = 0;
            if (!this.pending.size)
                return;
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 650, () => {
                this.timer = 0;
                const items = this.pending;
                this.pending = new Map();
                const live = new Set(global.display.list_all_windows());
                for (const [win, snapshot] of items) {
                    if (live.has(win) && candidate(win))
                        this.settle(win, snapshot);
                }
                return GLib.SOURCE_REMOVE;
            });
        });
        const release = (_source, win) => this.pending.delete(win);
        listen(global.display, 'grab-op-begin', release);
        listen(Main.overview, 'window-drag-begin', release);
    }

    settle(win, {before, frame, workspace, time, maximized}) {
        const after = this.output;
        if (!after || win.get_monitor() !== after.i || win.get_workspace() !== workspace ||
            before.name !== after.name)
            return;
        if (win.get_client_type() === Meta.WindowClientType.X11 && !maximized &&
            !win.get_maximize_flags() && !win.get_tile_match() && time === win.get_user_time() &&
            win.allows_move() && win.allows_resize() && !Main.overview.visible) {
            const target = restoreFrame(before, after, frame, win.get_frame_rect(),
                win.get_work_area_for_monitor(after.i));
            if (target)
                win.move_resize_frame(false, target.x, target.y, target.width, target.height);
        }
        repaint(win);
    }

    destroy() {
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.pending.clear();
    }
}
