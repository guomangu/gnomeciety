import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

// A short dwell also works on internal edges without placing barriers between
// monitors. Never hide an overview that the native pressure barrier just opened.
export class Corner {
    signals = [];

    start(menu, settings) {
        const listen = (object, signal, callback) =>
            this.signals.push([object, object.connect(signal, callback)]);
        this.system = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this.tracker = global.backend.get_cursor_tracker();
        const key = 'corner-assist';
        const toggle = new PopupMenu.PopupSwitchMenuItem(_('Aperçu au coin supérieur gauche'),
            settings.get_boolean(key));
        menu.addMenuItem(toggle);
        const sync = () => {
            this.stop();
            const enabled = settings.get_boolean(key);
            toggle.setToggleState(enabled);
            if (enabled && this.system.get_boolean('enable-hot-corners') &&
                Main.sessionMode.currentMode === 'user' && !Main.sessionMode.isLocked)
                this.signal = this.tracker.connect('position-invalidated', () => this.motion());
        };
        listen(toggle, 'toggled', (_row, value) => {
            if (settings.get_boolean(key) !== value && !settings.set_boolean(key, value))
                sync();
        });
        listen(settings, 'changed::' + key, sync);
        listen(this.system, 'changed::enable-hot-corners', sync);
        listen(Main.sessionMode, 'updated', sync);
        listen(Main.layoutManager, 'monitors-changed', () => this.reset());
        listen(Main.layoutManager, 'hot-corners-changed', () => this.reset());
        // A native corner may have opened and closed the overview before the
        // dwell expires. Do not rearm until the pointer leaves this corner.
        listen(Main.overview, 'showing', () => this.cancelTimer());
        sync();
    }

    current() {
        const [x, y, mods] = global.get_pointer();
        const mask = Clutter.ModifierType;
        if (mods & (mask.BUTTON1_MASK | mask.BUTTON2_MASK | mask.BUTTON3_MASK))
            return null;
        return Main.layoutManager.monitors.find(m =>
            x >= m.x && x < m.x + 3 && y >= m.y && y < m.y + 3) ?? null;
    }

    allowed(monitor) {
        return !monitor.inFullscreen && Main.sessionMode.currentMode === 'user' &&
            !Main.sessionMode.isLocked && Main.actionMode === Shell.ActionMode.NORMAL &&
            !Main.overview.visible && !Main.overview.visibleTarget && !Main.overview.animationInProgress &&
            Main.overview.shouldToggleByCornerOrButton();
    }

    motion() {
        const monitor = this.current();
        if (this.monitor === monitor)
            return;
        this.reset();
        this.monitor = monitor;
        if (!monitor || !this.allowed(monitor))
            return;
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 250, () => {
            this.timer = 0;
            if (this.current() === monitor && this.allowed(monitor))
                Main.overview.show();
            return GLib.SOURCE_REMOVE;
        });
    }

    cancelTimer() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
    }

    reset() {
        this.cancelTimer();
        this.monitor = null;
    }

    stop() {
        this.reset();
        if (this.signal)
            this.tracker.disconnect(this.signal);
        this.signal = 0;
    }

    destroy() {
        this.stop();
        for (const [object, signal] of this.signals.splice(0))
            object.disconnect(signal);
    }
}
