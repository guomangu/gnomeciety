import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import St from 'gi://St';
import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {WorkspaceBridge} from './bridge.js';

const bus = 'org.example.DistributedDesktops1';
const path = '/org/example/DistributedDesktops1';
const iface = bus + '.Manager1';
const clean = name => name.replace(/[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g, ' ').slice(0, 64);

// Navigation changes the current menu without triggering its close-on-activate.
const NavigationItem = GObject.registerClass(class NavigationItem extends PopupMenu.PopupMenuItem {
    _init(text, action) {
        super._init(text);
        this.action = action;
    }

    activate() {
        this.action();
    }
});

function label(menu, text) {
    const row = new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false});
    menu.addMenuItem(row);
    return row.label;
}

export default class Computers extends Extension {
    enable() {
        try {
            this._start();
        } catch (error) {
            this.disable();
            throw error;
        }
    }

    _start() {
        this.settings = this.getSettings();
        this.bridge = new WorkspaceBridge(this.settings);
        this.cancel = new Gio.Cancellable();
        this.views = new Map();
        this.operations = new Map();
        this.button = new PanelMenu.Button(0, _('Ordinateurs'));
        this.button.add_child(new St.Icon({
            icon_name: 'computer-symbolic', style_class: 'system-status-icon',
            accessible_name: _('Ordinateurs'),
        }));
        const menu = this.button.menu;
        this.status = label(menu, _('Ordinateurs'));
        this.list = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this.list);
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        menu.addAction(_('Réessayer'), () => this.refresh());
        menu.addAction(_('Gérer les ordinateurs'), () => this.openPreferences());
        Main.panel.addToStatusArea(this.uuid, this.button);
        menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this.refresh();
            if (!open && this.dirty && this.cancel && !this.cancel.is_cancelled()) {
                this.dirty = false;
                this.refresh();
            }
        });
        this.signal = Gio.DBus.session.signal_subscribe(bus, iface, null, path,
            null, Gio.DBusSignalFlags.NONE, (conn, sender, object, type, name, args) => {
                if (name === 'HostsChanged') {
                    // Avoid destroying a pending list while its host becomes online.
                    if (menu.isOpen)
                        this.dirty = true;
                    else
                        this.refresh();
                }
                if (name === 'OperationChanged') {
                    const [id, state, detail] = args.deepUnpack();
                    if (!['DONE', 'FAILED'].includes(state))
                        return;
                    const host = this.operations.get(id);
                    if (host && state === 'DONE' && detail) {
                        this.views.set(host, detail);
                        this.refresh();
                    }
                    this.operations.delete(id);
                    this.status.text = state === 'DONE' ? _('Terminé') : clean(detail);
                }
            });
        this.watch = Gio.bus_watch_name(Gio.BusType.SESSION, bus, Gio.BusNameWatcherFlags.NONE,
            () => this.refresh(), () => {
                this.list.removeAll();
                this.status.text = _('Compagnon indisponible');
                this.operations.clear();
                this.views.clear();
            });
        this.refresh();
    }

    call(method, signature, values, reply, onError = null) {
        const token = this.cancel;
        Gio.DBus.session.call(bus, path, iface, method, new GLib.Variant(signature, values),
            null, Gio.DBusCallFlags.NONE, 15000, token, (connection, result) => {
                if (token.is_cancelled())
                    return;
                try {
                    reply(...connection.call_finish(result).deepUnpack());
                } catch (error) {
                    this.status.text = clean(error.message.split(': ').pop());
                    onError?.();
                }
            });
    }

    run(method, signature, values, viewHost = null) {
        this.status.text = _('Demande en cours…');
        this.call(method, signature, [...values, GLib.uuid_string_random()], id => {
            if (viewHost)
                this.operations.set(id, viewHost);
        });
    }

    refresh() {
        const generation = this.generation = {};
        this.call('GetSnapshot', '(t)', [0], (_revision, hosts) => {
            if (generation !== this.generation)
                return;
            this.list.removeAll();
            this.status.text = hosts.length ? _('Ordinateurs') : _('Aucun hôte configuré');
            for (const [id, name, state, permissions] of hosts) {
                const route = permissions.find(p => p.startsWith('route:'))?.slice(6) ?? '?';
                const title = `${clean(name)} (${clean(id)}) · ${clean(route)} · ${clean(state)}`;
                const sub = new PopupMenu.PopupSubMenuMenuItem(title);
                this.list.addMenuItem(sub);
                const menu = sub.menu;
                const results = new PopupMenu.PopupMenuSection();
                let current;
                const load = (apps, cursor = '') => {
                    current = {};
                    const request = current;
                    results.removeAll();
                    label(results, _('Chargement…'));
                    const ready = () => {
                        if (generation !== this.generation || request !== current)
                            return false;
                        results.removeAll();
                        return true;
                    };
                    if (apps) {
                        this.call('ListApps', '(sss)', [id, '', cursor], (items, next) => {
                            if (!ready())
                                return;
                            if (!items.length)
                                label(results, _('Aucune application'));
                            for (const [app, text] of items) {
                                results.addAction(clean(text), () => this.run('Launch',
                                    '(sssss)', [id, app, this.settings.get_string('profile'), 'current']));
                            }
                            if (next)
                                results.addMenuItem(new NavigationItem(_('Page suivante'), () => load(true, next)));
                        }, ready);
                    } else {
                        this.call('ListWorkspaces', '(s)', [id], (session, revision, cards) => {
                            if (!ready())
                                return;
                            for (const [key, text, active, count] of cards) {
                                const title = `${clean(text)} · ${count} ${_('fenêtre(s)')}`;
                                if (active)
                                    label(results, title + ' · ' + _('actif'));
                                else
                                    results.addAction(title, () => this.run('ActivateWorkspace',
                                        '(sssts)', [id, session, key, revision]));
                            }
                        }, ready);
                    }
                };
                for (const [text, apps] of [[_('Applications'), true], [_('Bureaux'), false]]) {
                    const item = new NavigationItem(text, () => load(apps));
                    menu.addMenuItem(item);
                }
                menu.addMenuItem(results);
                if (this.views.get(id)?.startsWith('external-')) {
                    menu.addAction(_('Après déconnexion dans le client, retirer la vue'), () => {
                        this.views.delete(id);
                        this.refresh();
                    });
                } else if (this.views.has(id)) {
                    menu.addAction(_('Fermer la vue'), () => this.call('CloseView',
                        '(s)', [this.views.get(id)], closed => {
                            if (closed)
                                this.views.delete(id);
                            this.refresh();
                        }));
                } else {
                    for (const [text, mode] of [[_('Jouer · Moonlight'), 'moonlight'],
                        [_('Voir · Remmina'), 'remmina']]) {
                        menu.addAction(text, () => {
                            const source = this.settings.get_string('source').trim();
                            if (source)
                                this.run('OpenView', '(ssss)', [id, mode, source], id);
                            else
                                this.status.text = _('Vérifiez la source dans les préférences');
                        });
                    }
                }
            }
        });
    }

    disable() {
        this.cancel?.cancel();
        if (this.watch)
            Gio.bus_unwatch_name(this.watch);
        if (this.signal)
            Gio.DBus.session.signal_unsubscribe(this.signal);
        this.watch = this.signal = 0;
        this.dirty = false;
        this.bridge?.destroy();
        this.button?.destroy();
        this.bridge = this.button = this.settings = this.list = this.status = null;
        this.operations = this.views = this.cancel = null;
    }
}
