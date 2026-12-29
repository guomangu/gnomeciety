import Shell from 'gi://Shell';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// One-way edges allow entry from another output. Never warp the pointer.
export function edges(frame, monitor, dir) {
    const left = Math.max(frame.x, monitor.x);
    const top = Math.max(frame.y, monitor.y);
    const right = Math.min(frame.x + frame.width, monitor.x + monitor.width) - 1;
    const bottom = Math.min(frame.y + frame.height, monitor.y + monitor.height) - 1;
    if (![left, top, right, bottom].every(Number.isSafeInteger) ||
        left < 0 || top < 0 || right - left < 160 || bottom - top < 120)
        return [];
    return [
        [left, top, left, bottom, dir.POSITIVE_X],
        [right, top, right, bottom, dir.NEGATIVE_X],
        [left, top, right, top, dir.POSITIVE_Y],
        [left, bottom, right, bottom, dir.NEGATIVE_Y],
    ];
}

export class GamePointer {
    constructor(settings, matchesGame) {
        this.matchesGame = matchesGame;
        this.settings = settings;
        this.barriers = [];
        this.signals = [];
        this.windowSignals = [];
        this.binding = false;
        const listen = (obj, name, fn = () => this.sync()) =>
            this.signals.push([obj, obj.connect(name, fn)]);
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
        listen(settings, 'changed::game-pointer');
        this.sync();
    }

    clear() {
        if (this.binding) {
            Main.wm.removeKeybinding('release-game-pointer');
            this.binding = false;
        }
        for (const barrier of this.barriers.splice(0))
            barrier.destroy();
        for (const [win, id] of this.windowSignals.splice(0))
            win.disconnect(id);
    }

    sync() {
        this.clear();
        if (!this.settings.get_boolean('game-pointer') || this.drag ||
            Main.overview.visible || Main.sessionMode.currentMode !== 'user')
            return;
        const win = global.display.get_focus_window();
        if (!win || win.minimized || win.get_window_type() !== Meta.WindowType.NORMAL ||
            win.get_transient_for() || !this.matchesGame(win))
            return;
        const monitor = Main.layoutManager.monitors[win.get_monitor()];
        if (!monitor)
            return;
        try {
            const id = Main.wm.addKeybinding('release-game-pointer', this.settings,
                Meta.KeyBindingFlags.NONE, Shell.ActionMode.NORMAL,
                () => this.settings.set_boolean('game-pointer', false));
            this.binding = id !== Meta.KeyBindingAction.NONE;
            if (!this.binding)
                return;
            for (const [x1, y1, x2, y2, directions] of
                edges(win.get_frame_rect(), monitor, Meta.BarrierDirection)) {
                this.barriers.push(new Meta.Barrier({backend: global.backend,
                    x1, y1, x2, y2, directions}));
            }
            for (const name of ['position-changed', 'size-changed', 'notify::title', 'notify::minimized', 'unmanaged'])
                this.windowSignals.push([win, win.connect(name, () =>
                    name === 'unmanaged' ? this.clear() : this.sync())]);
        } catch (error) {
            this.clear();
            console.warn('Game pointer unavailable', error);
        }
    }

    destroy() {
        this.clear();
        for (const [obj, id] of this.signals.splice(0))
            obj.disconnect(id);
    }
}
