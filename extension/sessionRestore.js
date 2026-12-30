// The companion owns intentions, identity checks, backoff and launch arbitration.
// The Shell only authorizes work during an unlocked session.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

function describe(state) {
    switch (state) {
    case 'ACTIVE': return _('Application ouverte');
    case 'PENDING': return _('En attente du poste');
    case 'STARTING': return _('Réouverture en cours');
    case 'RETRY': return _('Nouvelle tentative prévue');
    case 'PAUSED': return _('Reprise suspendue');
    case 'BLOCKED': return _('Vérifiez les accès puis relancez manuellement');
    default: return _('État de reprise inconnu');
    }
}

export class SessionRestore {
    constructor(settings, menu, Action, Section, clean, bus, path, iface) {
        this.settings = settings;
        this.Action = Action;
        this.clean = clean;
        this.destination = [bus, path, iface];
        this.rows = [];
        this.switch = new PopupMenu.PopupSwitchMenuItem(_('Reprendre les sessions au démarrage'),
            settings.get_boolean('restore-sessions'));
        menu.addMenuItem(this.switch);
        this.switch.connect('toggled', (_row, enabled) => {
            if (!settings.set_boolean('restore-sessions', enabled))
                this.switch.setToggleState(settings.get_boolean('restore-sessions'));
        });
        // A second nested submenu would close Options in GNOME 51.
        this.summary = new Action(_('Reprise des applications Waypipe'), () => {
            this.expanded = !this.expanded;
            this.draw();
            if (this.expanded)
                this.pulse();
        });
        menu.addMenuItem(this.summary);
        this.list = new Section(0.32);
        menu.addMenuItem(this.list);
        this.draw();
        this.changed = settings.connect('changed::restore-sessions', () => {
            this.switch.setToggleState(settings.get_boolean('restore-sessions'));
            this.pulse();
        });
        this.mode = Main.sessionMode.connect('updated', () => this.pulse());
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 10000, () => {
            this.pulse();
            return GLib.SOURCE_CONTINUE;
        });
        this.pulse();
    }

    unlocked() {
        const shield = Main.screenShield;
        return Main.sessionMode.currentMode === 'user' && !Main.sessionMode.isLocked &&
            !shield?.active && !shield?.locked && shield?._loginSession?.Active !== false;
    }

    enabled() {
        return this.unlocked() && this.settings.get_boolean('restore-sessions');
    }

    pulse() {
        if (this.destroyed)
            return;
        const enabled = this.enabled();
        if (this.request && this.last === enabled)
            return;
        // Invalidate an outstanding positive authorization immediately on lock.
        this.request?.cancel();
        const token = this.request = new Gio.Cancellable();
        this.last = enabled;
        Gio.DBus.session.call(...this.destination, 'RestoreWaypipe',
            new GLib.Variant('(b)', [enabled]), new GLib.VariantType('(a(sss))'),
            enabled ? Gio.DBusCallFlags.NONE : Gio.DBusCallFlags.NO_AUTO_START,
            4000, token, (conn, result) => {
                if (this.destroyed || this.request !== token)
                    return;
                this.request = null;
                if (enabled !== this.enabled())
                    return this.pulse();
                let rows;
                try {
                    [rows] = conn.call_finish(result).deepUnpack();
                } catch {
                    // Service activation and remote boot are independent.
                    // Keep retrying even if the panel never opens.
                    rows = null;
                }
                const signature = JSON.stringify(rows);
                if (this.signature !== signature) {
                    this.signature = signature;
                    this.rows = rows ?? [];
                    this.offline = rows === null;
                    this.draw();
                }
            });
    }

    draw() {
        this.list.removeAll();
        this.list.actor.visible = Boolean(this.expanded);
        this.summary.label.text = _('Reprise des applications Waypipe') +
            (this.rows.length ? ' · ' + this.rows.length : '');
        if (!this.expanded)
            return;
        if (!this.rows.length) {
            this.list.addMenuItem(new PopupMenu.PopupMenuItem(
                this.offline ? _('Compagnon indisponible') : _('Aucune application à reprendre'),
                {reactive: false, can_focus: false}));
            return;
        }
        for (const [host, app, state] of this.rows) {
            const title = this.clean(host) + ' · ' + this.clean(app.replace(/\.desktop$/i, ''));
            const row = new this.Action(title + '\n' + describe(state) + '\n' +
                _('Oublier sans fermer'), () => this.forget(host, app));
            row.label.clutter_text.line_wrap = true;
            row.label.clutter_text.ellipsize = 0;
            this.list.addMenuItem(row);
        }
    }

    forget(host, app) {
        if (this.destroyed || this.removing || !this.unlocked() ||
            !this.rows.some(([h, a]) => host === h && app === a))
            return;
        this.removing = new Gio.Cancellable();
        Gio.DBus.session.call(...this.destination, 'ForgetWaypipe',
            new GLib.Variant('(ss)', [host, app]), new GLib.VariantType('(b)'),
            Gio.DBusCallFlags.NO_AUTO_START, 4000, this.removing, (conn, result) => {
                if (this.destroyed)
                    return;
                this.removing = null;
                let removed = false;
                try {
                    [removed] = conn.call_finish(result).deepUnpack();
                } catch {
                    // A timed out request may already have taken effect.
                }
                if (!removed && this.unlocked())
                    Main.notify(_('Ordinateurs'), _('Impossible de confirmer l’oubli de cette application.'));
                this.request?.cancel();
                this.request = null;
                this.pulse();
            });
    }

    destroy() {
        if (this.destroyed)
            return;
        this.destroyed = true;
        GLib.Source.remove(this.timer);
        this.settings.disconnect(this.changed);
        Main.sessionMode.disconnect(this.mode);
        this.request?.cancel();
        this.removing?.cancel();
        // The last pause must survive cancellation of the extension's requests.
        Gio.DBus.session.call(...this.destination, 'RestoreWaypipe',
            new GLib.Variant('(b)', [false]), null,
            Gio.DBusCallFlags.NO_AUTO_START, 1500, null, null);
    }
}
