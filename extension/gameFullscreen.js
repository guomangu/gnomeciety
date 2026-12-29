import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

function isGame(win) {
    return /^Borderlands 2 \(32-bit, DX9\)$/i.test(win.get_title() ?? '');
}

function target(win) {
    if (!win || win.minimized || win.get_window_type() !== Meta.WindowType.NORMAL ||
        win.get_transient_for() || !win.is_fullscreen() ||
        !isGame(win))
        return null;
    const monitor = Main.layoutManager.monitors[win.get_monitor()];
    if (!monitor)
        return null;
    const {x, y, width, height} = monitor;
    if (![x, y, width, height].every(Number.isSafeInteger) || width <= 0 || height <= 0)
        return null;
    return [x, y, width, height];
}

// A Waypipe surface may paint outside a correctly configured Mutter frame.
// Keep the clip in actor coordinates. Never replace another extension's clip.
function viewport(actor, [x, y, width, height]) {
    const [ok, left, top] = actor.transform_stage_point(x, y);
    const [end, right, bottom] = actor.transform_stage_point(x + width, y + height);
    if (!ok || !end || ![left, top, right, bottom].every(Number.isFinite) ||
        right <= left || bottom <= top)
        return null;
    return [left, top, right - left, bottom - top].map(Math.fround);
}

export class GameFullscreen {
    constructor() {
        this.signals = [];
        this.windowSignals = [];
        const listen = (obj, name, cb = () => this.sync()) =>
            this.signals.push([obj, obj.connect(name, cb)]);
        listen(global.display, 'notify::focus-window');
        listen(global.display, 'grab-op-begin', () => {
            this.drag = true;
            this.clear();
        });
        listen(global.display, 'grab-op-end', () => {
            this.drag = false;
            this.sync();
        });
        listen(Main.layoutManager, 'monitors-changed');
        listen(Main.overview, 'showing', () => this.clear());
        listen(Main.overview, 'hidden');
        listen(Main.sessionMode, 'updated');
        this.sync();
    }

    sync() {
        this.clear();
        if (this.drag || Main.overview.visible || Main.sessionMode.currentMode !== 'user')
            return;
        const win = global.display.get_focus_window();
        if (!win || win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for())
            return;
        const listen = (obj, name, cb) =>
            this.windowSignals.push([obj, obj.connect(name, cb)]);
        listen(win, 'unmanaged', () => this.clear());
        // Proton can set the final title and fullscreen state after focus.
        listen(win, 'notify::title', () => this.sync());
        if (!isGame(win))
            return;
        for (const name of ['notify::fullscreen', 'notify::minimized'])
            listen(win, name, () => this.sync());
        if (!win.is_fullscreen() || win.minimized)
            return;
        for (const name of ['position-changed', 'size-changed', 'notify::main-monitor',
            'highest-scale-monitor-changed'])
            listen(win, name, () => this.schedule(win));
        this.actor = win.get_compositor_private?.();
        if (this.actor) {
            listen(this.actor, 'notify::allocation', () => this.schedule(win));
            listen(this.actor, 'destroy', () => {
                this.actor = null;
                this.clear();
            });
        }
        this.schedule(win);
    }

    schedule(win) {
        if (this.timer)
            return;
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {
            this.timer = 0;
            if (win === global.display.get_focus_window() && !Main.overview.visible &&
                Main.sessionMode.currentMode === 'user')
                this.fit(win);
            return GLib.SOURCE_REMOVE;
        });
    }

    fit(win) {
        const rect = target(win);
        if (!rect) {
            this.unclip();
            return;
        }
        const {x, y, width, height} = win.get_frame_rect();
        const key = rect.join(',');
        // Rearm after convergence, never while the client keeps rejecting
        // the same configure on this monitor.
        if (key === [x, y, width, height].join(',')) {
            this.requested = null;
        } else if (key !== this.requested) {
            this.requested = key;
            win.move_resize_frame(false, ...rect);
        }
        if (!this.actor)
            return;
        const clip = viewport(this.actor, rect);
        if (clip && this.clip && this.actor.has_clip &&
            clip.every((v, i) => v === this.clip[i]))
            return;
        this.unclip();
        if (clip && !this.actor.has_clip) {
            this.actor.set_clip(...clip);
            this.clip = clip;
        }
    }

    unclip() {
        if (this.clip && this.actor?.has_clip &&
            this.actor.get_clip().every((v, i) => v === this.clip[i]))
            this.actor.remove_clip();
        this.clip = null;
    }

    clear() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.unclip();
        this.requested = null;
        this.actor = null;
        for (const [obj, id] of this.windowSignals.splice(0))
            obj.disconnect(id);
    }

    destroy() {
        this.clear();
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
    }
}
