import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// KWin checks the Linux evdev code, independent of the keyboard layout.
const KEY_RIGHTCTRL = 97;

// KWin 6.8's nested Wayland backend advertises the *next* action in its title.
// The companion separately verifies the compositor process. A title alone
// must never authorize sending a key, and an unknown state is not a toggle.
function locked(win) {
    const match = /^KDE Wayland Compositor WL-0 — Press right control (key to grab|to ungrab) pointer$/.exec(win.get_title() ?? '');
    return match ? match[1] === 'to ungrab' : null;
}

export class IsolatedPointer {
    constructor(settings, identify) {
        this.settings = settings;
        this.identify = identify;
        this.nextWarning = 0;
        this.signals = [];
        this.windowSignals = [];
        const listen = (obj, signal, fn = () => this.sync()) =>
            this.signals.push([obj, obj.connect(signal, fn)]);
        listen(global.display, 'notify::focus-window', () => this.sync(true));
        listen(global.display, 'grab-op-begin', () => {
            this.drag = true;
            this.clear();
        });
        listen(global.display, 'grab-op-end', () => {
            this.drag = false;
            this.sync();
        });
        listen(Main.overview, 'showing', () => this.clear());
        listen(Main.overview, 'hidden');
        listen(Main.sessionMode, 'updated');
        listen(settings, 'changed::game-pointer');
        this.sync();
    }

    active(win, pid) {
        return !this.drag && !Main.overview.visible && Main.sessionMode.currentMode === 'user' &&
            this.settings.get_boolean('game-pointer') &&
            global.display.get_focus_window() === win && !win.minimized &&
            win.get_client_type() === Meta.WindowClientType.WAYLAND &&
            win.get_window_type() === Meta.WindowType.NORMAL && !win.get_transient_for() &&
            win.get_pid() === pid;
    }

    sync(focusChanged = false) {
        this.clear();
        const win = global.display.get_focus_window();
        if (!win || !this.settings.get_boolean('game-pointer'))
            return;
        const pid = win.get_pid();
        if (!(pid > 1) || !this.active(win, pid))
            return;
        const state = {win, pid, named: locked(win) !== null, pending: null,
            release: false, retry: false, armed: false};
        this.state = state;
        const listen = (name, fn) => this.windowSignals.push([win, win.connect(name, fn)]);
        listen('unmanaged', () => this.clear());
        listen('notify::minimized', () => this.sync());
        listen('notify::fullscreen', () => this.sync());
        listen('notify::title', () => {
            // Allow a late initial title. A grab/ungrab acknowledgement must
            // not rearm a button that the player is still holding down.
            if (state.named !== (locked(win) !== null))
                this.sync();
        });
        if (!state.named)
            return;
        const focusTime = focusChanged ? GLib.get_monotonic_time() : null;
        this.checkOwner(state, focusTime);
    }

    checkOwner(state, focusTime, attempt = 0) {
        const {win, pid} = state;
        const current = () => this.state === state && this.active(win, pid) && locked(win) !== null;
        this.identify(pid, owned => {
            if (!current())
                return;
            if (owned !== true) {
                // The KWin surface may take focus before its helper registers.
                const delay = [250, 750, 1500][attempt];
                if (delay !== undefined) {
                    this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
                        this.timer = 0;
                        if (current())
                            this.checkOwner(state, null, attempt + 1);
                        return GLib.SOURCE_REMOVE;
                    });
                }
                return;
            }
            this.routePointer(state);
            // Only an immediate reply on a real focus change may count a
            // still-pressed focus click. Never replay input after a retry.
            const recentFocus = focusTime !== null && GLib.get_monotonic_time() - focusTime < 150000;
            state.down = !recentFocus && Boolean(global.get_pointer()[2] & Clutter.ModifierType.BUTTON1_MASK);
            if (recentFocus) {
                this.sample(state);
                if (!current())
                    return;
            }
            // Mutter dispatches native Wayland input before stage captured-event.
            // Sample only the primary button and Super, only during this focus.
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 16, () => {
                if (this.state !== state || !this.active(win, pid)) {
                    if (this.state === state)
                        this.timer = 0;
                    return GLib.SOURCE_REMOVE;
                }
                this.sample(state);
                return GLib.SOURCE_CONTINUE;
            });
        });
    }

    // KWin 6.8 locks the parent wl_surface but draws into a full-size
    // subsurface. Mutter 51 requires pointer focus on the exact lock target.
    // Keep the bottom surface interactive and change only input picking.
    routePointer(state) {
        const win = state.win;
        const actor = win.get_compositor_private?.();
        if (!actor || !win.is_fullscreen())
            return;
        const container = actor.get_children().find(a =>
            a.constructor.$gtype?.name === 'MetaSurfaceContainerActorWayland');
        const layers = container?.get_children() ?? [];
        const base = layers[0];
        if (layers.length < 2 || !base.reactive || base.width <= 0 || base.height <= 0 ||
            !layers.every(a => a.constructor.$gtype?.name === 'MetaSurfaceActorWayland'))
            return;
        for (const layer of layers.slice(1)) {
            if (!layer.reactive || layer.x !== base.x || layer.y !== base.y ||
                layer.width !== base.width || layer.height !== base.height)
                continue;
            const changed = state.layers ??= new Map();
            if (!changed.has(layer))
                changed.set(layer, layer.connect('destroy', () => changed.delete(layer)));
            layer.reactive = false;
        }
    }

    sample(state) {
        const {win} = state;
        const [x, y, mods] = global.get_pointer();
        const mask = Clutter.ModifierType;
        const down = Boolean(mods & mask.BUTTON1_MASK);
        const pressed = down && !state.down;
        const released = !down && state.down;
        if (pressed)
            this.routePointer(state);
        state.down = down;
        const grabbed = locked(win);
        if (grabbed === null)
            return;
        const now = GLib.get_monotonic_time();
        const superDown = Boolean(mods & (mask.SUPER_MASK | mask.MOD4_MASK));
        // Wait for the implicit button grab to end. The pointer must stay
        // within the authenticated surface for the entire sampled click.
        if (superDown || grabbed || state.pending !== null) {
            state.armed = false;
        } else if (pressed || state.armed) {
            state.armed = this.inside(win, x, y);
        }
        if (superDown && !state.superDown) {
            state.release = grabbed || state.pending === true;
            state.retry = false;
        }
        state.superDown = superDown;
        if (state.pending === grabbed) {
            state.pending = null;
            state.retry = false;
        }
        if (state.pending !== null) {
            if (now < state.until)
                return;
            const failedCapture = state.pending && !state.release;
            state.pending = null;
            // KWin may retain a stale one-shot request after an involuntary
            // unlock. Only retry the original capture once, never a release.
            if (failedCapture) {
                if (state.retry && !down && this.inside(win, x, y)) {
                    state.retry = false;
                    this.toggle(state, true, now);
                } else {
                    this.warn(now);
                }
                return;
            }
        }
        if (grabbed && state.release) {
            this.toggle(state, false, now);
        } else if (!grabbed) {
            state.release = false;
            if (released && state.armed) {
                state.armed = false;
                state.retry = true;
                this.toggle(state, true, now);
            }
        }
    }

    inside(win, x, y) {
        const rect = win.get_frame_rect();
        return x >= rect.x && x < rect.x + rect.width && y >= rect.y && y < rect.y + rect.height;
    }

    warn(now) {
        if (now < this.nextWarning)
            return;
        this.nextWarning = now + 10000000;
        Main.notify(_('Jeu'), _('KWin n’a pas confirmé la capture de la souris. Cliquez à nouveau dans le jeu.'));
    }

    toggle(state, capture, now) {
        const {win, pid} = state;
        const focus = global.stage.get_key_focus?.();
        if ((focus && focus !== global.stage) || global.stage.is_grabbed ||
            this.state !== state || !this.active(win, pid) || locked(win) !== !capture)
            return;
        state.release = false;
        state.pending = capture;
        state.until = now + 750000;
        try {
            const seat = global.stage.get_context().get_backend().get_default_seat();
            this.keyboard ??= seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
            this.keyboard.notify_key(now, KEY_RIGHTCTRL, Clutter.KeyState.PRESSED);
            this.keyboard.notify_key(now + 1, KEY_RIGHTCTRL, Clutter.KeyState.RELEASED);
        } catch {
            // No alternate input backend or unbounded retries on failure.
            this.clear();
            if (capture)
                this.warn(now);
        }
    }

    clear() {
        const layers = this.state?.layers;
        this.state = null;
        for (const [layer, id] of layers ?? []) {
            layer.disconnect(id);
            layer.reactive = true;
        }
        layers?.clear();
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.keyboard = null;
        for (const [win, id] of this.windowSignals.splice(0))
            win.disconnect(id);
    }

    destroy() {
        this.clear();
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
    }
}
