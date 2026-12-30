// Test extension copied only to a disposable headless Shell. Never packaged.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import {IsolatedScale} from './isolatedScale.js';
import {IsolatedBounds} from './isolatedBounds.js';
import {IsolatedPointer} from './isolatedPointer.js';

export default class Lab extends Extension {
    enable() {
        if (GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-lab' ||
            GLib.getenv('DD_TEST_HOME') !== GLib.get_home_dir() ||
            !GLib.get_home_dir().startsWith('/tmp/dd-lab.'))
            return;
        Main.overview.hide();
        // Only the attestation service and the settings are simulated.
        const identify = (_pid, reply) => reply(true);
        this.bounds = new IsolatedBounds(identify);
        this.scale = new IsolatedScale(identify, () => false, this.bounds);
        this.pointer = new IsolatedPointer({
            get_boolean: () => true, connect: () => 0, disconnect() {},
        }, identify);
        const seat = global.stage.get_context().get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this.key(42); // Announce the virtual keyboard before KWin starts.
        const ready = GLib.build_filenamev([GLib.get_home_dir(), 'sdl-ready']);
        let tick = 0;
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 400, () => {
            const win = global.get_window_actors().map(a => a.meta_window)
                .find(w => w?.get_title()?.startsWith('KDE Wayland Compositor '));
            if (!win || !GLib.file_test(ready, GLib.FileTest.EXISTS))
                return GLib.SOURCE_CONTINUE;
            const r = win.get_frame_rect();
            const now = GLib.get_monotonic_time();
            if (tick === 6 && global.stage.is_grabbed)
                this.key(1); // Escape dismisses the shortcuts dialog.
            if (tick === 5 || (tick >= 14 && tick <= 20))
                this.mouse.notify_relative_motion(now, 50, 30);
            if (tick === 3 || tick === 9)
                this.mouse.notify_absolute_motion(now, r.x + 100, r.y + 150);
            if ([4, 5, 10, 11].includes(tick))
                this.mouse.notify_button(now, 1, tick % 2 === 0
                    ? Clutter.ButtonState.PRESSED : Clutter.ButtonState.RELEASED);
            if (tick === 8 || tick === 20)
                win.move_to_monitor(1 - win.get_monitor());
            tick++;
            return GLib.SOURCE_CONTINUE;
        });
    }

    key(code) {
        const now = GLib.get_monotonic_time();
        this.keyboard.notify_key(now, code, Clutter.KeyState.PRESSED);
        this.keyboard.notify_key(now + 1, code, Clutter.KeyState.RELEASED);
    }

    disable() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.pointer?.destroy();
        this.scale?.destroy();
        this.bounds?.destroy();
        this.pointer = this.scale = this.bounds = this.mouse = this.keyboard = null;
    }
}
