import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import {fitFrame, managesOwnFrame} from './windowFit.js';

// Mutter expresses both frame and work area in logical pixels. Reapplying
// monitor scale here would shrink windows twice on mixed-DPI setups.
export class ImportedWindows {
    constructor(identify) {
        this.identify = identify;
        this.tracked = new Map();
        this.pending = new Map();
        this.signals = [];
        this.started = false;
        this.delegated = false;
    }

    setDelegated(enabled) {
        if (enabled === this.delegated)
            return;
        this.delegated = enabled;
        if (enabled)
            this.suspend();
        else if (this.started)
            this.observe();
    }

    start() {
        if (this.started)
            return;
        this.started = true;
        if (!this.delegated)
            this.observe();
    }

    observe() {
        const listen = (obj, signal, handler) =>
            this.signals.push([obj, obj.connect(signal, handler)]);
        listen(global.window_manager, 'map', (_wm, actor) => this.inspect(actor.meta_window));
        listen(global.display, 'workareas-changed', () => {
            for (const win of this.tracked.keys())
                this.schedule(win);
        });
        listen(global.display, 'grab-op-begin', (_display, win) => {
            this.drag = win;
            const state = this.tracked.get(win);
            if (state && !state.preferred && !win.get_maximize_flags() && !win.is_fullscreen()) {
                const {width, height} = win.get_frame_rect();
                if (width > 0 && height > 0)
                    state.preferred = {width, height};
            }
        });
        listen(global.display, 'grab-op-end', (_display, win, op) => {
            this.drag = null;
            const state = this.tracked.get(win);
            if (!state)
                return;
            if (op !== Meta.GrabOp.MOVING && op !== Meta.GrabOp.MOVING_UNCONSTRAINED &&
                op !== Meta.GrabOp.KEYBOARD_MOVING)
                state.preferred = null;
            this.schedule(win);
        });
        for (const actor of global.get_window_actors())
            this.inspect(actor.meta_window);
    }

    inspect(win) {
        if (this.delegated || !this.started || !win || win.get_window_type() !== Meta.WindowType.NORMAL ||
            win.get_client_type() !== Meta.WindowClientType.WAYLAND ||
            win.get_transient_for() || this.pending.has(win) || this.tracked.has(win))
            return;
        const pid = win.get_pid();
        if (!(pid > 1))
            return;
        const id = win.connect('unmanaged', () => this.forget(win));
        this.pending.set(win, id);
        this.identify(pid, owned => {
            if (this.pending.get(win) !== id)
                return;
            this.forget(win);
            if (owned && win.get_pid() === pid)
                this.track(win);
        });
    }

    track(win) {
        if (this.delegated || !this.started || this.tracked.has(win))
            return;
        this.forget(win);
        const state = {signals: [], timer: 0, preferred: null};
        this.tracked.set(win, state);
        state.signals.push(win.connect('unmanaged', () => this.forget(win)));
        state.signals.push(win.connect('notify::main-monitor', () => this.schedule(win)));
        state.signals.push(win.connect('size-changed', () => {
            // Steam may replace a small bootstrap frame after the first map.
            // Ignore our own configure and never fight the user's resize.
            if (this.drag === win || !state.until || GLib.get_monotonic_time() > state.until ||
                state.applied)
                return;
            this.schedule(win, false);
        }));
        this.schedule(win);
    }

    schedule(win, reset = true) {
        const state = this.tracked.get(win);
        if (!state || this.drag === win)
            return;
        if (reset) {
            state.until = GLib.get_monotonic_time() + 3000000;
            state.applied = false;
        }
        if (state.timer)
            GLib.Source.remove(state.timer);
        state.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 180, () => {
            state.timer = 0;
            if (this.drag !== win && this.tracked.get(win) === state)
                this.fit(win, state);
            return GLib.SOURCE_REMOVE;
        });
    }

    fit(win, state) {
        if (this.delegated || !this.started)
            return;
        const monitor = win.get_monitor();
        if (monitor < 0 || managesOwnFrame(win) || win.minimized || win.is_fullscreen() || win.get_maximize_flags() ||
            win.get_tile_match() || !win.allows_move() || !win.allows_resize() ||
            win.get_window_type() !== Meta.WindowType.NORMAL || win.get_transient_for())
            return;
        const frame = win.get_frame_rect();
        const area = win.get_work_area_for_monitor(monitor);
        const target = fitFrame(frame, area, state.preferred);
        if (!target)
            return;
        if (!state.preferred && (target.width !== frame.width || target.height !== frame.height))
            state.preferred = {width: frame.width, height: frame.height};
        state.applied = true;
        win.move_resize_frame(false, target.x, target.y, target.width, target.height);
    }

    forget(win) {
        if (this.pending.has(win)) {
            win.disconnect(this.pending.get(win));
            this.pending.delete(win);
        }
        const state = this.tracked.get(win);
        if (state?.timer)
            GLib.Source.remove(state.timer);
        for (const id of state?.signals ?? [])
            win.disconnect(id);
        this.tracked.delete(win);
    }

    clear() {
        for (const win of [...this.pending.keys(), ...this.tracked.keys()])
            this.forget(win);
        this.drag = null;
    }

    destroy() {
        this.started = false;
        this.suspend();
    }

    suspend() {
        for (const [obj, id] of this.signals)
            obj.disconnect(id);
        this.signals = [];
        this.clear();
    }
}
