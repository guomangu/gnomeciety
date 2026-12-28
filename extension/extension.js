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
    returns = new Map();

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
                if (name === 'OperationChanged')
                    this.finish(...args.deepUnpack());
            });
        this.watch = Gio.bus_watch_name(Gio.BusType.SESSION, bus, Gio.BusNameWatcherFlags.NONE,
            () => this.refresh(), () => {
                this.generation = null;
                this.cancel.cancel();
                this.cancel = new Gio.Cancellable();
                this.returns.clear();
                this.list.removeAll();
                this.status.text = _('Compagnon indisponible');
                this.resetOperations();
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

    resetOperations() {
        for (const op of this.operations?.values() ?? []) {
            if (op.timer)
                GLib.Source.remove(op.timer);
        }
        this.operations?.clear();
    }

    finish(id, state, detail) {
        const op = this.operations.get(id);
        if (!op || state === 'PENDING')
            return;
        if (op.timer)
            GLib.Source.remove(op.timer);
        this.operations.delete(id);
        const ok = state === 'DONE';
        if (ok && op.method === 'OpenView' && detail) {
            this.views.set(op.values[0], detail);
            this.refresh();
        }
        const result = ok ? _('Terminé') : clean(detail || state);
        this.status.text = result;
        if (op.method === 'ActivateWorkspace') {
            const [host, session, target] = op.values;
            this.call('ListWorkspaces', '(s)', [host], (current, revision, cards) => {
                const verified = current === session && cards.filter(row => row[2]).length === 1 && cards.some(
                    ([key, , active]) => key === target && active);
                if (ok && verified && op.source && cards.some(([key]) => key === op.source) &&
                    this.returns.get(host) === op.pendingReturn) {
                    this.returns.set(host, {session, source: op.source, target, revision});
                }
                if (this.returns.get(host) === op.pendingReturn)
                    this.returns.delete(host);
                const message = !ok ? result : verified
                    ? _('Bureau actif confirmé') : _('Activation non confirmée');
                this.status.text = message;
                op.render?.(current, revision, cards);
                Main.notify(_('Ordinateurs'), host + ' · ' + message);
            }, () => {
                if (this.returns.get(host) === op.pendingReturn)
                    this.returns.delete(host);
                Main.notify(_('Ordinateurs'), host + ' · ' +
                    (ok ? _('Activation non confirmée') : result));
            });
        } else if (!ok) {
            Main.notify(_('Ordinateurs'), result);
        }
    }

    run(method, signature, values, render = null, source = null) {
        const pendingReturn = {pending: true};
        if (source)
            this.returns.set(values[0], pendingReturn);
        this.status.text = _('Demande en cours…');
        this.call(method, signature, [...values, GLib.uuid_string_random()], id => {
            const op = {method, values, render, source, pendingReturn};
            this.operations.set(id, op);
            // Recover a missed signal without repeating the operation.
            op.timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, method === 'Launch' ? 95 : 15, () => {
                op.timer = 0;
                this.call('Status', '(s)', [id], (state, detail) =>
                    this.finish(id, state === 'PENDING' ? 'UNKNOWN_OUTCOME' : state, detail),
                () => this.finish(id, 'UNKNOWN_OUTCOME', ''));
                return GLib.SOURCE_REMOVE;
            });
        }, () => {
            if (this.returns.get(values[0]) === pendingReturn)
                this.returns.delete(values[0]);
            Main.notify(_('Ordinateurs'), this.status.text);
        });
    }

    refresh() {
        const generation = this.generation = {};
        this.call('GetSnapshot', '(t)', [0], (_revision, hosts) => {
            if (generation !== this.generation)
                return;
            for (const host of this.returns.keys()) {
                if (!hosts.some(([key, , , rights]) => key === host &&
                    rights.includes('workspaces.list') && rights.includes('workspace.activate')))
                    this.returns.delete(host);
            }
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
                                if (permissions.includes('app.prepare'))
                                    results.addAction(clean(text), () => this.run('Launch',
                                        '(sssss)', [id, app, this.settings.get_string('profile'), 'current']));
                                else
                                    label(results, clean(text));
                            }
                            if (next)
                                results.addMenuItem(new NavigationItem(_('Page suivante'), () => load(true, next)));
                        }, ready);
                    } else {
                        const render = (session, revision, cards) => {
                            if (!ready())
                                return;
                            const canChange = permissions.includes('workspace.activate');
                            if (!canChange)
                                label(results, _('Lecture seule'));
                            const activeCards = cards.filter(card => card[2]);
                            const source = activeCards.length === 1 ? activeCards[0][0] : null;
                            const previous = this.returns.get(id);
                            const origin = cards.find(card => card[0] === previous?.source);
                            const canReturn = canChange && origin && previous.session === session &&
                                previous.target === source;
                            if (!canReturn && !previous?.pending)
                                this.returns.delete(id);

                            const choose = (title, key, text, returning) => {
                                results.addMenuItem(new NavigationItem(title, () => {
                                    if (!ready())
                                        return;
                                    label(results, clean(id) + ' · ' + clean(text));
                                    label(results, _('Ce changement peut masquer Remmina.'));
                                    const cancel = new NavigationItem(_('Annuler'), () => load(false));
                                    results.addMenuItem(cancel);
                                    let submitted = false;
                                    results.addMenuItem(new NavigationItem(_('Activer ce bureau'), () => {
                                        if (submitted || !ready())
                                            return;
                                        submitted = true;
                                        const stale = () => {
                                            if (!ready())
                                                return;
                                            this.returns.delete(id);
                                            label(results, _('Bureaux ou droits modifiés. Rechargez la liste.'));
                                        };
                                        label(results, _('Chargement…'));
                                        this.call('GetSnapshot', '(t)', [0], (_rev, hosts) => {
                                            if (!ready())
                                                return;
                                            const rights = hosts.find(row => row[0] === id)?.[3];
                                            if (!rights?.includes('workspaces.list') ||
                                                !rights.includes('workspace.activate'))
                                                return stale();
                                            this.call('ListWorkspaces', '(s)', [id], (sid, rev, rows) => {
                                                if (!ready())
                                                    return;
                                                const active = rows.filter(row => row[2]);
                                                if (sid !== session || rev !== revision || active.length !== 1 ||
                                                    active[0][0] !== source || !rows.some(row => row[0] === key && !row[2]) ||
                                                    (returning && this.returns.get(id) !== previous))
                                                    return stale();
                                                this.returns.delete(id);
                                                this.run('ActivateWorkspace', '(sssts)',
                                                    [id, session, key, revision], render, returning ? null : source);
                                            }, stale);
                                        }, stale);
                                    }));
                                    cancel.grab_key_focus();
                                }));
                            };
                            if (canReturn)
                                choose(_('Revenir au bureau précédent'), origin[0], origin[1], true);
                            for (const [key, text, active, count] of cards) {
                                const title = `${clean(text)} · ${count} ${_('fenêtre(s)')}`;
                                if (active || !canChange || !source)
                                    label(results, active ? title + ' · ' + _('actif') : title);
                                else
                                    choose(title, key, text, canReturn && key === origin[0]);
                            }
                        };
                        this.call('ListWorkspaces', '(s)', [id], render, ready);
                    }
                };
                for (const [text, apps] of [[_('Applications'), true], [_('Bureaux'), false]]) {
                    if (!permissions.includes(apps ? 'catalog.list' : 'workspaces.list'))
                        continue;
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
                } else if (permissions.includes('view.open')) {
                    for (const [text, mode] of [[_('Jouer · Moonlight'), 'moonlight'],
                        [_('Voir · Remmina'), 'remmina']]) {
                        menu.addAction(text, () => {
                            const source = this.settings.get_string('source').trim();
                            if (source)
                                this.run('OpenView', '(ssss)', [id, mode, source]);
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
        this.returns.clear();
        this.resetOperations();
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
