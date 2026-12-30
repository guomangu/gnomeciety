import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
export default class Lab extends Extension {
    enable() {
        if (GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-lab' ||
            GLib.getenv('DD_TEST_HOME') !== GLib.get_home_dir() ||
            !GLib.get_home_dir().startsWith('/tmp/dd-lab.'))
            return;
        const seat = global.stage.get_context().get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this.keyboard.notify_key(GLib.get_monotonic_time(), 42, Clutter.KeyState.PRESSED);
        this.keyboard.notify_key(GLib.get_monotonic_time(), 42, Clutter.KeyState.RELEASED);
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {
            if (Main.overview.visible) Main.overview.hide();
            if (!this.moved) { this.mouse.notify_absolute_motion(GLib.get_monotonic_time(), 400, 300); this.moved = true; }
            const win = global.get_window_actors().map(a => a.meta_window)
                .find(w => w?.get_title()?.startsWith('KDE Wayland Compositor '));
            if (!win || !win.get_frame_rect().width)
                return GLib.SOURCE_CONTINUE;
            if (!this.active) {
                Main.activateWindow(win);
                this.mouse.notify_absolute_motion(GLib.get_monotonic_time(), 400, 300);
                this.active = true;
            }
            if (global.stage.is_grabbed) {
                this.keyboard.notify_key(GLib.get_monotonic_time(), 1, Clutter.KeyState.PRESSED);
                this.keyboard.notify_key(GLib.get_monotonic_time(), 1, Clutter.KeyState.RELEASED);
            }
            this.mouse.notify_relative_motion(GLib.get_monotonic_time(), 5, 3);
            return GLib.SOURCE_CONTINUE;
        });
    }
    disable() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.mouse = this.keyboard = null;
    }
}
