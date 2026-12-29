import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// Both rectangles are in logical stage coordinates. Clutter's clip is local
// to the buffer, whose origin may differ from the undecorated frame.
function localClip(buffer, monitor) {
    const left = Math.max(buffer.x, monitor.x);
    const top = Math.max(buffer.y, monitor.y);
    const right = Math.min(buffer.x + buffer.width, monitor.x + monitor.width);
    const bottom = Math.min(buffer.y + buffer.height, monitor.y + monitor.height);
    if (right <= left || bottom <= top)
        return [0, 0, 0, 0];
    return [left - buffer.x, top - buffer.y, right - left, bottom - top];
}

// Keep compositor layers and effects within the monitor without transforming
// the client or replacing a clip owned by Shell or another extension.
export class IsolatedBounds {
    constructor(identify) {
        this.identify = identify;
        this.windows = new Map();
        this.signals = [];
        const on = (obj, name, cb) => this.signals.push([obj, obj.connect(name, cb)]);
        const refresh = () => {
            for (const entry of this.windows.values())
                this.update(entry);
        };
        on(global.window_manager, 'map', (_wm, actor) => this.track(actor));
        on(global.display, 'notify::focus-window', () => {
            const actor = global.display.get_focus_window()?.get_compositor_private();
            if (actor)
                this.track(actor);
        });
        for (const signal of ['window-left-monitor', 'window-entered-monitor']) {
            on(global.display, signal, (_d, _index, win) => {
                const entry = this.windows.get(win);
                if (entry)
                    this.update(entry);
            });
        }
        on(global.display, 'grab-op-begin', (_d, win) => {
            this.drag = win;
            refresh();
        });
        on(global.display, 'grab-op-end', () => {
            this.drag = null;
            refresh();
        });
        on(Main.layoutManager, 'monitors-changed', refresh);
        on(Main.overview, 'showing', refresh);
        on(Main.overview, 'hidden', refresh);
        on(Main.sessionMode, 'updated', refresh);
        for (const actor of global.get_window_actors())
            this.track(actor);
    }

    track(actor) {
        const win = actor.meta_window;
        if (!win || win.get_client_type() !== Meta.WindowClientType.WAYLAND ||
            win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for() ||
            !win.get_title()?.startsWith('KDE Wayland Compositor ') || win.get_pid() <= 1)
            return;
        const existing = this.windows.get(win);
        if (existing) {
            this.update(existing);
            return;
        }
        const entry = {win, actor, pid: win.get_pid(), ids: [], transitions: 0};
        this.windows.set(win, entry);
        entry.ids.push(win.connect('unmanaged', () => this.forget(entry)));
        for (const signal of ['notify::fullscreen', 'notify::minimized', 'position-changed', 'size-changed'])
            entry.ids.push(win.connect(signal, () => this.update(entry)));
        this.update(entry);
    }

    // A fullscreen cycle can temporarily restore a larger windowed frame.
    // Keep the same ownership checks throughout, including overlapping cycles.
    begin(win) {
        const actor = win.get_compositor_private();
        if (actor && !this.windows.has(win))
            this.track(actor);
        const entry = this.windows.get(win);
        if (entry && ++entry.transitions === 1)
            this.update(entry);
    }

    end(win) {
        const entry = this.windows.get(win);
        if (entry?.transitions && --entry.transitions === 0)
            this.update(entry);
    }

    update(entry) {
        const {win, pid, actor} = entry;
        this.release(entry);
        if (this.drag === win || Main.overview.visible || Main.sessionMode.currentMode !== 'user' ||
            win.minimized || (!win.is_fullscreen() && !entry.transitions) || win.get_pid() !== pid ||
            win.get_compositor_private() !== actor)
            return;
        if (!entry.owned) {
            if (!entry.waiting) {
                entry.waiting = true;
                this.identify(pid, owned => {
                    entry.waiting = false;
                    if (owned === true && this.windows.get(win) === entry) {
                        entry.owned = true;
                        this.update(entry);
                    }
                });
            }
            return;
        }
        const monitor = Main.layoutManager.monitors[win.get_monitor()];
        if (!monitor || actor.has_clip)
            return;
        entry.clip = localClip(win.get_buffer_rect(), monitor);
        actor.set_clip(...entry.clip);
    }

    release(entry) {
        if (!entry.clip)
            return;
        const actor = entry.actor;
        const clip = entry.clip;
        entry.clip = null;
        if (actor.has_clip && actor.get_clip().every((v, i) => v === clip[i]))
            actor.remove_clip();
    }

    forget(entry) {
        this.windows.delete(entry.win);
        this.release(entry);
        for (const id of entry.ids)
            entry.win.disconnect(id);
    }

    destroy() {
        for (const [obj, id] of this.signals)
            obj.disconnect(id);
        for (const entry of this.windows.values())
            this.forget(entry);
    }
}
