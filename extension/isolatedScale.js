import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

function candidate(win) {
    return win && win.get_client_type() === Meta.WindowClientType.WAYLAND &&
        win.get_window_type() === Meta.WindowType.NORMAL && !win.get_transient_for() &&
        win.get_title()?.startsWith('KDE Wayland Compositor ') && win.get_pid() > 1;
}

// Snapshot logical geometry, not the monitor object that Shell may mutate.
// Mutter and KWin negotiate physical pixels when fullscreen is requested.
function geometry(monitor, index) {
    if (!monitor)
        return null;
    const scale = monitor.geometry_scale ?? global.display.get_monitor_scale(index);
    const values = [monitor.width, monitor.height, scale];
    return values.every(n => Number.isFinite(n) && n > 0) ? values.join('/') : null;
}

// Mutter can complete a move without intervention. Avoid breaking an
// existing pointer lock when both frame and buffer already match. A change
// in scale still needs renegotiation even for equal logical rectangles.
function settled(win, monitor, from, target) {
    if (from.split('/')[2] !== target.split('/')[2])
        return false;
    const matches = rect => rect && ['x', 'y', 'width', 'height'].every(key =>
        Number.isFinite(monitor[key]) && rect[key] === monitor[key]);
    return matches(win.get_frame_rect?.()) && matches(win.get_buffer_rect?.());
}

function destination(monitor) {
    return monitor && [monitor.x, monitor.y, monitor.width, monitor.height].join('/');
}

// Only an output transition or configuration change can arm a refresh.
// Pointer motion and application resizes are not triggers.
export class IsolatedScale {
    constructor(identify, manualBusy = () => false, bounds = null, identifyGame = null) {
        this.bounds = bounds;
        this.identify = identify;
        this.manualBusy = manualBusy;
        this.pending = new Map();
        this.signals = [];
        const listen = (obj, signal, cb) => this.signals.push([obj, obj.connect(signal, cb)]);
        this.starting = new Map();
        if (identifyGame) {
            const seen = new WeakSet(global.get_window_actors().map(a => a.meta_window).filter(Boolean));
            listen(global.window_manager, 'map', (_wm, actor) => {
                const win = actor.meta_window;
                if (!win || seen.has(win))
                    return;
                seen.add(win);
                this.placeGame(win, identifyGame);
            });
        }
        this.outputs = Main.layoutManager.monitors.map(geometry);
        listen(global.display, 'window-left-monitor', (_d, index, win) =>
            this.begin(win, this.outputs[index]));
        listen(global.display, 'window-entered-monitor', (_d, _index, win) => this.schedule(win));
        listen(Main.layoutManager, 'monitors-changed', () => {
            const previous = this.outputs;
            this.outputs = Main.layoutManager.monitors.map(geometry);
            for (const actor of global.get_window_actors()) {
                const win = actor.meta_window;
                if (!candidate(win))
                    continue;
                const index = win.get_monitor();
                if (this.pending.has(win))
                    this.schedule(win);
                else if (previous[index] !== this.outputs[index] && win.is_fullscreen())
                    this.begin(win, previous[index]);
            }
        });
        const reschedule = () => {
            for (const win of this.pending.keys())
                this.schedule(win);
        };
        listen(global.display, 'grab-op-begin', (_display, win) => {
            // A new user drag takes precedence over an in-flight restoration.
            const state = this.pending.get(win);
            if (state)
                state.target = null;
            this.cancelStart(win);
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

    // Only a new game may follow the primary output on first map. Never
    // reposition a running session on focus, extension reload or a later move.
    placeGame(win, identifyGame) {
        if (!candidate(win) || this.blocked() || this.manualBusy() || !win.is_fullscreen() ||
            win.minimized || this.starting.has(win))
            return;
        const layout = Main.layoutManager;
        const from = win.get_monitor();
        const target = layout.primaryIndex;
        const output = layout.monitors[target];
        if (!output || !layout.monitors[from] || from === target)
            return;
        const state = {pid: win.get_pid(), id: win.connect('unmanaged', () => this.cancelStart(win))};
        this.starting.set(win, state);
        const valid = () => this.starting.get(win) === state && !this.blocked() &&
            !this.manualBusy() && candidate(win) && win.get_pid() === state.pid &&
            win.is_fullscreen() && !win.minimized && win.get_monitor() === from &&
            layout.primaryIndex === target && layout.monitors[target] === output;
        const check = retry => {
            identifyGame(state.pid, owned => {
                if (this.starting.get(win) !== state)
                    return;
                if (!valid())
                    return this.cancelStart(win);
                // The session helper can register just after KWin maps.
                if (owned !== true && retry) {
                    state.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
                        state.timer = 0;
                        if (valid())
                            check(false);
                        else
                            this.cancelStart(win);
                        return GLib.SOURCE_REMOVE;
                    });
                    return;
                }
                this.cancelStart(win);
                if (owned === true)
                    win.move_to_monitor(target);
            });
        };
        check(true);
    }

    cancelStart(win) {
        const state = this.starting.get(win);
        if (!state)
            return;
        this.starting.delete(win);
        if (state.timer)
            GLib.Source.remove(state.timer);
        win.disconnect(state.id);
    }

    begin(win, from) {
        this.cancelStart(win);
        if (!candidate(win) || this.manualBusy() || !from)
            return;
        // Preserve the departure geometry during a rapid sequence of moves.
        if (!this.pending.has(win)) {
            const id = win.connect('unmanaged', () => this.clear(win));
            this.pending.set(win, {id, pid: win.get_pid(), from, revision: 0});
        }
        this.schedule(win);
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
            const target = geometry(Main.layoutManager.monitors[index], index);
            const sameWindow = () => candidate(win) && win.get_pid() === state.pid;
            const valid = () => sameWindow() && !this.manualBusy() && !win.minimized &&
                win.get_monitor() === index && win.is_fullscreen() &&
                target === geometry(Main.layoutManager.monitors[index], index);
            if (state.restore) {
                // Even a monitor removal or minimization during the cycle must
                // not strand the authenticated compositor in windowed mode.
                this.finish(win, state);
            } else if (!target || target === state.from || !valid()) {
                this.clear(win);
            } else {
                this.identify(state.pid, owned => {
                    if (!current() || this.blocked())
                        return;
                    if (owned !== true || !valid()) {
                        this.clear(win);
                        return;
                    }
                    const monitor = Main.layoutManager.monitors[index];
                    if (settled(win, monitor, state.from, target)) {
                        this.clear(win);
                        return;
                    }
                    state.restore = true;
                    state.target = destination(monitor);
                    state.index = index;
                    try {
                        this.bounds?.begin(win);
                        win.unmake_fullscreen();
                        this.schedule(win);
                    } catch (error) {
                        this.clear(win);
                        throw error;
                    }
                });
            }
            return GLib.SOURCE_REMOVE;
        });
    }

    finish(win, state) {
        // Mutter can restore pre-fullscreen coordinates on the previous
        // monitor. Keep this transition pending through the move, so our own
        // monitor signals cannot arm a second fullscreen cycle.
        try {
            if (!state.restore || !candidate(win) || win.get_pid() !== state.pid)
                return;
            const monitors = Main.layoutManager.monitors;
            const index = state.target === destination(monitors[state.index])
                ? state.index : monitors.findIndex(m => destination(m) === state.target);
            try {
                if (state.target && index >= 0 && win.get_monitor() !== index)
                    win.move_to_monitor(index);
            } finally {
                if (this.pending.get(win) === state && !win.is_fullscreen())
                    win.make_fullscreen();
            }
        } finally {
            this.clear(win);
        }
    }

    clear(win) {
        const state = this.pending.get(win);
        if (!state)
            return;
        this.pending.delete(win);
        if (state.timer)
            GLib.Source.remove(state.timer);
        win.disconnect(state.id);
        if (state.restore)
            this.bounds?.end(win);
    }

    destroy() {
        for (const win of this.starting.keys())
            this.cancelStart(win);
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
        for (const [win, state] of this.pending)
            this.finish(win, state);
    }
}
