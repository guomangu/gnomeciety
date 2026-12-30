// Only the disposable Shell treats Meta-0 as the physical laptop panel.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import {InputShare} from './inputShare.js';
import {DisplayLink} from './displayLink.js';
import {WorkspaceBridge} from './bridge.js';

export default class Driver extends Extension {
    enable() {
        const home = GLib.get_home_dir();
        if (GLib.getenv('DD_HOME') !== home || !home.startsWith('/tmp/dd-rdp.') ||
            GLib.getenv('WAYLAND_DISPLAY') !== 'wayland-rdp')
            return;
        const profile = ['lab', 'left', 'a'.repeat(64)];
        const share = this.share = new InputShare({addMenuItem() {}}, {add_child() {}});
        share.selected = () => profile;
        this.bridge = new WorkspaceBridge({get_boolean: () => false});
        this.bridge.displayTransition = () => share.displayBlocked();
        const screens = {virtual: false, rdp: {get_boolean: () => true, get_string: () => 'extend'}};
        const shell = {screens, inputShare: share, cancel: new Gio.Cancellable()};
        const link = Object.assign(Object.create(DisplayLink.prototype), {
            shell, targets: [['lab']], draw() {}, sends: () => false, notify: msg => console.log(msg),
        });
        const update = () => {
            screens.virtual = Main.layoutManager.monitors.length > 1;
            share.setVirtual(screens.virtual);
            if (screens.virtual)
                GLib.file_set_contents(home + '/added', 'ok');
        };
        this.signal = Main.layoutManager.connect('monitors-changed', update);
        update();
        let started = false;
        let count = 0;
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
            if (!started && !share.blocked()) {
                started = true;
                share.start(...profile, true);
            } else if (share.session?.ready && !link.busy) {
                if (count++ < 3) {
                    link.connect('lab');
                } else {
                    share.stop();
                    GLib.file_set_contents(home + '/done', 'ok');
                    this.timer = 0;
                    return GLib.SOURCE_REMOVE;
                }
            }
            return GLib.SOURCE_CONTINUE;
        });
    }

    disable() {
        if (this.signal)
            Main.layoutManager.disconnect(this.signal);
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.bridge?.destroy();
        this.share?.destroy();
    }
}
