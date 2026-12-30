// Installed only in the disposable GNOME Shell started by pointer-lab.py.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import {IsolatedPointer} from './isolatedPointer.js';

export default class PointerLab extends Extension {
    enable() {
        const home = GLib.get_home_dir();
        if (GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-pointer-lab' ||
            GLib.getenv('DD_POINTER_HOME') !== home || !GLib.path_get_basename(home).startsWith('dd-pointer-'))
            return;
        Main.overview.hide();
        const seat = global.stage.get_context().get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this.pointer = new IsolatedPointer({
            get_boolean: () => true, connect: () => 0, disconnect() {},
        }, (_pid, reply) => reply(true));
        const key = (code, down) => this.keyboard.notify_key(GLib.get_monotonic_time(), code,
            down ? Clutter.KeyState.PRESSED : Clutter.KeyState.RELEASED);
        key(42, true); // Announce a keyboard before SDL connects.
        key(42, false);
        const ready = GLib.build_filenamev([home, 'sdl-ready']);
        let tick = 0;
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 310, () => {
            const win = global.display.get_focus_window();
            if (!win?.get_title()?.startsWith('KDE Wayland Compositor WL-0') ||
                !GLib.file_test(ready, GLib.FileTest.EXISTS))
                return GLib.SOURCE_CONTINUE;
            const now = GLib.get_monotonic_time();
            if (tick === 3) {
                const r = win.get_frame_rect();
                this.mouse.notify_absolute_motion(now, r.x + 100, r.y + 150);
            }
            if ([4, 5, 12, 13].includes(tick))
                this.mouse.notify_button(now, 1, tick % 2 === 0
                    ? Clutter.ButtonState.PRESSED : Clutter.ButtonState.RELEASED);
            if ([7, 8, 9, 16].includes(tick))
                this.mouse.notify_relative_motion(now, 50, 30);
            if ([10, 11, 18, 19].includes(tick))
                key(125, tick % 2 === 0); // Super left
            if (++tick === 20) {
                this.timer = 0;
                return GLib.SOURCE_REMOVE;
            }
            return GLib.SOURCE_CONTINUE;
        });
    }

    disable() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.pointer?.destroy();
        this.pointer = this.mouse = this.keyboard = null;
    }
}
