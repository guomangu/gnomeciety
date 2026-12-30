import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const RUNTIME_VERSION = '0.12.38';

const xml = `<node><interface name="org.example.DistributedDesktops1.Bridge1">
  <method name="SessionReady">
    <arg direction="out" type="b"/>
  </method>
  <method name="DisplayTransition">
    <arg direction="out" type="b"/>
  </method>
  <method name="RequestInput">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
    <arg direction="out" type="s"/>
  </method>
  <method name="HasWindow">
    <arg direction="in" type="s"/><arg direction="out" type="b"/>
  </method>
  <method name="Runtime">
    <arg direction="out" type="s"/><arg direction="out" type="u"/>
    <arg direction="out" type="b"/>
  </method>
  <method name="CheckDisplaySync">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
  </method>
  <method name="RestoreDisplay">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
    <arg direction="out" type="s"/>
  </method>
  <method name="ConnectDisplay">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
    <arg direction="out" type="s"/>
  </method>
  <method name="List">
    <arg direction="out" type="s"/><arg direction="out" type="t"/>
    <arg direction="out" type="a(ssbu)"/>
  </method>
  <method name="Activate">
    <arg direction="in" type="s"/><arg direction="in" type="s"/>
    <arg direction="in" type="t"/><arg direction="out" type="b"/>
  </method>
</interface></node>`;

function reject(invocation, reason) {
    const code = ['DENIED', 'SESSION_LOCKED', 'STALE_WORKSPACE'].includes(reason)
        ? reason : 'BRIDGE_ERROR';
    invocation.return_dbus_error(`org.example.DistributedDesktops1.${code}`, code);
}

export class WorkspaceBridge {
    constructor(settings) {
        this.settings = settings;
        this.manager = global.workspace_manager;
        this.ids = new WeakMap();
        this.session = GLib.uuid_string_random();
        this.revision = 1;
        this.signals = [];
        try {
            for (const name of ['workspace-added', 'workspace-removed',
                'workspaces-reordered', 'active-workspace-changed']) {
                this.signals.push(this.manager.connect(name, () => {
                    this.revision++;
                    this.pending?.(name === 'active-workspace-changed' ? null : 'STALE_WORKSPACE');
                }));
            }
            this.exported = Gio.DBusExportedObject.wrapJSObject(xml, this);
            this.exported.export(Gio.DBus.session, '/org/example/DistributedDesktops1/Bridge');
        } catch (error) {
            this.destroy();
            throw error;
        }
    }

    _activeSession() {
        // GNOME 51 keeps the current logind proxy on ScreenShield.
        const shield = Main.screenShield;
        if (shield?.locked !== false || shield.active ||
            shield._loginSession?.Active !== true ||
            Main.sessionMode.currentMode !== 'user')
            throw new Error('SESSION_LOCKED');
    }

    _check(control = false) {
        this._activeSession();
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

    SessionReadyAsync(_args, invocation) {
        let ready = false;
        try {
            this._activeSession();
            ready = true;
        } catch {
            // An unavailable logind proxy is not proof of an unlocked session.
        }
        invocation.return_value(new GLib.Variant('(b)', [ready]));
    }

    DisplayTransitionAsync(_args, invocation) {
        // A local CLI starting after the SSH reply may race the first monitor.
        invocation.return_value(new GLib.Variant('(b)', [Boolean(this.displayTransition?.())]));
    }

    RequestInputAsync([peer, pin], invocation) {
        try {
            this._activeSession();
            if (!this.onInput || !/^[A-Za-z0-9_-]{1,48}$/.test(peer) || !/^[a-f0-9]{64}$/.test(pin))
                throw new Error('DENIED');
            invocation.return_value(new GLib.Variant('(s)', [this.onInput(peer, pin)]));
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    HasWindowAsync([app], invocation) {
        try {
            this._check();
            const found = this.hasWindow?.(app) === true;
            invocation.return_value(new GLib.Variant('(b)', [found]));
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    RuntimeAsync(_args, invocation) {
        // Snapshot only the loaded code and delegation, never window data.
        try {
            const state = Main.extensionManager.lookup('o-tiling@oliwebd.github.com')?.state ?? 99;
            const delegated = this.windowStatus?.();
            if (typeof delegated !== 'boolean')
                return reject(invocation, 'BRIDGE_ERROR');
            invocation.return_value(new GLib.Variant('(sub)', [RUNTIME_VERSION, state, delegated]));
        } catch {
            reject(invocation, 'BRIDGE_ERROR');
        }
    }

    CheckDisplaySyncAsync([peer, source], invocation) {
        try {
            this._check();
            const key = peer + '@' + source;
            if (!this.settings.get_strv('display-peers').includes(key) ||
                !this.settings.get_strv('rdp-receive').includes(key))
                throw new Error('DENIED');
            invocation.return_value(new GLib.Variant('()', []));
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    RestoreDisplayAsync([peer, source], invocation) {
        if (!this.settings.get_boolean('restore-sessions'))
            return reject(invocation, 'SESSION_LOCKED');
        if (!this.settings.get_strv('display-peers').includes(peer + '@' + source))
            return reject(invocation, 'DENIED');
        return this._display(peer, source, invocation, true);
    }

    ConnectDisplayAsync([peer, source], invocation) {
        return this._display(peer, source, invocation, false);
    }

    _display(peer, source, invocation, automatic) {
        try {
            this._check();
            if (!this.onDisplay || !/^[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}$/.test(peer) ||
                !/^[0-9.]{7,15}$/.test(source))
                throw new Error('DENIED');
            const state = this.onDisplay(peer, source, automatic);
            invocation.return_value(new GLib.Variant('(s)', [state]));
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    ListAsync(_args, invocation) {
        try {
            this._check();
            const cards = this._spaces().map((space, i) => [
                this.ids.get(space), `${_('Bureau')} ${i + 1}`,
                space === this.manager.get_active_workspace(),
                // On primary-only layouts, secondary windows belong to every
                // workspace, including the empty trailing one.
                space.list_windows().filter(w => !w.skip_taskbar && !w.is_on_all_workspaces()).length,
            ]);
            invocation.return_value(new GLib.Variant('(sta(ssbu))',
                [this.session, this.revision, cards]));
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    ActivateAsync([session, id, revision], invocation) {
        try {
            this._check(true);
            const space = this._spaces().find(w => this.ids.get(w) === id);
            if (!space || session !== this.session || revision !== this.revision)
                return reject(invocation, 'STALE_WORKSPACE');
            if (this.pending)
                return reject(invocation, 'DENIED');
            const active = () => this.manager.get_active_workspace() === space;
            const done = () => invocation.return_value(new GLib.Variant('(b)', [true]));
            if (active())
                return done();
            let timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 2400, () => {
                timer = 0;
                this.pending?.('STALE_WORKSPACE');
                return GLib.SOURCE_REMOVE;
            });
            this.pending = reason => {
                this.pending = null;
                if (timer)
                    GLib.Source.remove(timer);
                if (reason)
                    return reject(invocation, reason);
                try {
                    this._check(true);
                    if (active())
                        done();
                    else
                        reject(invocation, 'STALE_WORKSPACE');
                } catch (error) {
                    reject(invocation, error.message);
                }
            };
            try {
                space.activate(global.get_current_time());
            } catch {
                this.pending?.('BRIDGE_ERROR');
            }
        } catch (error) {
            reject(invocation, error.message);
        }
    }

    destroy() {
        this.pending?.('DENIED');
        for (const signal of this.signals.splice(0))
            this.manager.disconnect(signal);
        this.exported?.unexport();
        this.displayTransition = null;
        this.onInput = null;
        this.hasWindow = null;
        this.windowStatus = null;
        this.exported = null;
    }
}
