import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const xml = `<node><interface name="org.example.DistributedDesktops1.Bridge1">
  <method name="List">
    <arg direction="out" type="s"/><arg direction="out" type="t"/>
    <arg direction="out" type="a(ssbu)"/>
  </method>
  <method name="Activate">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
    <arg direction="in" type="t"/><arg direction="out" type="b"/>
  </method>
</interface></node>`;

export class WorkspaceBridge {
    constructor(settings) {
        this.settings = settings;
        this.manager = global.workspace_manager;
        this.ids = new WeakMap();
        this.session = GLib.uuid_string_random();
        this.revision = 1;
        this.exported = Gio.DBusExportedObject.wrapJSObject(xml, this);
        this.exported.export(Gio.DBus.session, '/org/example/DistributedDesktops1/Bridge');
        this.signals = ['notify::n-workspaces', 'workspaces-reordered',
            'active-workspace-changed'].map(name => this.manager.connect(name, () => {
            this.revision++;
            this.pending?.(false);
        }));
    }

    _check(control = false) {
        if (!Main.screenShield || Main.screenShield.locked ||
            Main.sessionMode.currentMode !== 'user')
            throw new Error('SESSION_LOCKED');
        if (!this.settings.get_boolean('share') ||
            (control && !this.settings.get_boolean('activate')))
            throw new Error('DENIED');
    }

    _spaces() {
        return Array.from({length: this.manager.n_workspaces}, (_, i) => {
            const space = this.manager.get_workspace_by_index(i);
            if (!this.ids.has(space))
                this.ids.set(space, GLib.uuid_string_random());
            return space;
        });
    }

    List() {
        this._check();
        const cards = this._spaces().map((space, i) => [
            this.ids.get(space), `${_('Bureau')} ${i + 1}`,
            space === this.manager.get_active_workspace(),
            space.list_windows().filter(w => !w.skip_taskbar).length,
        ]);
        return [this.session, this.revision, cards];
    }

    ActivateAsync([session, id, revision], invocation) {
        const fail = code => invocation.return_dbus_error(
            `org.example.DistributedDesktops1.${code}`, code);
        try {
            this._check(true);
            const space = this._spaces().find(w => this.ids.get(w) === id);
            if (!space || session !== this.session || revision !== this.revision)
                return fail('STALE_WORKSPACE');
            if (this.pending)
                return fail('DENIED');
            const active = () => this.manager.get_active_workspace() === space;
            const done = () => invocation.return_value(new GLib.Variant('(b)', [true]));
            if (active())
                return done();
            const timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 2400, () => {
                this.pending(true);
                return GLib.SOURCE_REMOVE;
            });
            this.pending = expired => {
                this.pending = null;
                if (!expired)
                    GLib.Source.remove(timer);
                if (!expired && active())
                    done();
                else
                    fail('STALE_WORKSPACE');
            };
            try {
                space.activate(global.get_current_time());
            } catch {
                this.pending?.(false);
            }
        } catch (error) {
            fail(error.message === 'SESSION_LOCKED' ? 'SESSION_LOCKED' : 'DENIED');
        }
    }

    destroy() {
        this.pending?.(false);
        this.exported.unexport();
        this.signals.forEach(id => this.manager.disconnect(id));
    }
}
