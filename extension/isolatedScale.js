import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

function candidate(win) {
    return win && win.get_client_type() === Meta.WindowClientType.WAYLAND &&
        win.get_window_type() === Meta.WindowType.NORMAL && !win.get_transient_for() &&
        win.get_title()?.startsWith('KDE Wayland Compositor ') && win.get_pid() > 1;
}

function scale(index) {
    return Main.layoutManager.monitors[index]?.geometry_scale;
}

// A nested compositor may retain its previous scale across outputs. Only a
// monitor transition can arm a correction. Resizes and pointer motion cannot.
export class IsolatedScale {
    constructor(identify, manualBusy = () => false) {
        this.identify = identify;
        this.manualBusy = manualBusy;
        this.pending = new Map();
        this.signals = [];
        const listen = (obj, signal, cb) => this.signals.push([obj, obj.connect(signal, cb)]);
        listen(global.display, 'window-left-monitor', (_d, index, win) => {
            if (!candidate(win) || this.manualBusy() || !scale(index))
                return;
            // Keep the first scale during rapid moves, including a round trip.
            if (!this.pending.has(win)) {
                const id = win.connect('unmanaged', () => this.clear(win));
                this.pending.set(win, {id, pid: win.get_pid(), from: scale(index), revision: 0});
            }
            this.schedule(win);
        });
        listen(global.display, 'window-entered-monitor', (_d, _index, win) => this.schedule(win));
        const reschedule = () => {
            for (const win of this.pending.keys())
                this.schedule(win);
        };
        listen(global.display, 'grab-op-begin', (_display, win) => {
            // A new user drag takes precedence over an in-flight restoration.
            const state = this.pending.get(win);
            if (state)
                state.target = null;
            this.drag = true;
            reschedule();
        });
        listen(global.display, 'grab-op-end', () => {
            this.drag = false;
            reschedule();
        });
        listen(Main.overview, 'showing', reschedule);
        listen(Main.overview, 'hidden', reschedule);
        listen(Main.sessionMode, 'updated', reschedule);
    }

    blocked() {
        return this.drag || Main.overview.visible || Main.sessionMode.currentMode !== 'user';
    }

    schedule(win) {
        const state = this.pending.get(win);
        if (!state)
            return;
        const revision = ++state.revision;
        if (state.timer)
            GLib.Source.remove(state.timer);
        state.timer = 0;
        if (this.blocked())
            return;
        const current = () => this.pending.get(win) === state && revision === state.revision;
        state.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, state.restore ? 200 : 300, () => {
            state.timer = 0;
            if (this.blocked())
                return GLib.SOURCE_REMOVE;
            const index = win.get_monitor();
            const valid = () => candidate(win) && win.get_pid() === state.pid &&
                !this.manualBusy() && !win.minimized && win.get_monitor() === index;
            if (!valid() || !scale(index)) {
                this.clear(win);
            } else if (state.restore) {
                this.finish(win, state);
                this.clear(win);
            } else if (state.from === scale(index) || !win.is_fullscreen()) {
                this.clear(win);
            } else {
                this.identify(state.pid, owned => {
                    if (!current() || this.blocked())
                        return;
                    if (owned !== true || !valid() || !win.is_fullscreen()) {
                        this.clear(win);
                        return;
                    }
                    state.restore = true;
                    state.target = Main.layoutManager.monitors[index];
                    state.index = index;
                    win.unmake_fullscreen();
                    this.schedule(win);
                });
            }
            return GLib.SOURCE_REMOVE;
        });
    }

    finish(win, state) {
        // Mutter can restore pre-fullscreen coordinates on the previous
        // monitor. Keep this transition pending through the move, so our own
        // monitor signals cannot arm a second fullscreen cycle.
        if (state.target && state.target === Main.layoutManager.monitors[state.index] &&
            win.get_monitor() !== state.index)
            win.move_to_monitor(state.index);
        win.make_fullscreen();
    }

    clear(win) {
        const state = this.pending.get(win);
        if (!state)
            return;
        this.pending.delete(win);
        if (state.timer)
            GLib.Source.remove(state.timer);
        win.disconnect(state.id);
    }

    destroy() {
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
        for (const [win, state] of this.pending) {
            if (state.restore && candidate(win) && win.get_pid() === state.pid)
                this.finish(win, state);
            this.clear(win);
        }
    }
}
