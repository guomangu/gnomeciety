import {SessionRestore} from './sessionRestore.js';
import {InputShare} from './inputShare.js';
import {IsolatedBounds} from './isolatedBounds.js';
import {IsolatedScale} from './isolatedScale.js';
import {IsolatedPointer} from './isolatedPointer.js';
import {GamePointer} from './gamePointer.js';
import {Corner} from "./corner.js";
import {gameOptions, measureLink} from './performance.js';
import {DisplayLink, run as runDisplay} from './displayLink.js';
import {DisplayResume} from './displayResume.js';
import {watchTiling} from './tiling.js';
import {ImportedWindows} from './importedWindows.js';
import {Screens} from './screens.js';
import {Activities} from './activities.js';
import {describeError} from './errors.js';
import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import {HybridWindows, WorkspaceImports} from './hybrid.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import St from 'gi://St';
import Shell from 'gi://Shell';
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
        this.pending = 0;
        this.connect('destroy', () => {
            if (this.pending)
                GLib.Source.remove(this.pending);
            this.pending = 0;
            this.action = null;
        });
    }

    activate() {
        // GNOME still reads the clicked actor after activate() returns.
        if (this.pending || !this.action)
            return;
        this.pending = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this.pending = 0;
            this.action?.();
            return GLib.SOURCE_REMOVE;
        });
    }
});

// The Shell submenu decides whether to scroll before the asynchronous reply.
// Keep its actions fixed while the result section handles its own overflow.
class ScrollSection extends PopupMenu.PopupMenuSection {
    constructor(fraction) {
        super();
        this.rows = [];
        const viewport = new St.ScrollView({child: this.box, overlay_scrollbars: false,
            reactive: true, clip_to_allocation: true, min_height: 0,
            enable_mouse_scrolling: true, enable_touch_scrolling: true});
        this.actor = viewport;
        viewport._delegate = this;
        viewport.set_policy(St.PolicyType.NEVER, St.PolicyType.AUTOMATIC);
        const resize = () => {
            const monitor = Main.layoutManager?.primaryMonitor;
            const scale = monitor ? St.ThemeContext.get_for_stage(global.stage).scale_factor : 1;
            const height = Math.floor((monitor?.height ?? 900) * fraction / scale);
            viewport.set_style('min-height: 0px; max-height: ' + Math.max(80, Math.min(420, height)) + 'px;');
        };
        resize();
        viewport.connect('scroll-event', (_actor, event) => this.scroll(event));
        viewport.connect('key-press-event', (_actor, event) => this.navigate(event.get_key_symbol()));
        viewport.connect('notify::mapped', () => {
            if (viewport.mapped)
                resize();
        });
    }

    scroll(event) {
        const adj = this.actor.vadjustment;
        const direction = event.get_scroll_direction();
        let delta;
        switch (direction) {
        case Clutter.ScrollDirection.UP:
            delta = -1;
            break;
        case Clutter.ScrollDirection.DOWN:
            delta = 1;
            break;
        case Clutter.ScrollDirection.SMOOTH:
            [, delta] = event.get_scroll_delta();
            break;
        default:
            return Clutter.EVENT_PROPAGATE;
        }
        const lower = adj.lower ?? 0;
        const limit = adj.upper - adj.page_size;
        if (!Number.isFinite(delta) || !delta || !(limit > lower))
            return Clutter.EVENT_PROPAGATE;
        const step = Math.max(24, adj.step_increment || 0);
        const value = Math.max(lower, Math.min(limit, adj.value + delta * step));
        if (value === adj.value)
            return Clutter.EVENT_PROPAGATE;
        adj.value = value;
        return Clutter.EVENT_STOP;
    }

    navigate(key) {
        const rows = this.rows.filter(row =>
            row.visible !== false && row.can_focus !== false && row.reactive !== false);
        const index = rows.indexOf(this.focused);
        if (index < 0)
            return Clutter.EVENT_PROPAGATE;
        const box = this.focused.get_allocation_box();
        const step = Math.max(1, Math.floor(this.actor.vadjustment.page_size /
            Math.max(1, box.y2 - box.y1)) || 1);
        let next;
        switch (key) {
        case Clutter.KEY_Up: next = index - 1; break;
        case Clutter.KEY_Down: next = index + 1; break;
        case Clutter.KEY_Page_Up: next = Math.max(0, index - step); break;
        case Clutter.KEY_Page_Down: next = Math.min(rows.length - 1, index + step); break;
        case Clutter.KEY_Home: next = 0; break;
        case Clutter.KEY_End: next = rows.length - 1; break;
        default: return Clutter.EVENT_PROPAGATE;
        }
        // At the ends let the surrounding menu move focus out of this section.
        if (!rows[next] || index === next)
            return Clutter.EVENT_PROPAGATE;
        this.keyboardTarget = rows[next];
        try {
            this.keyboardTarget.grab_key_focus();
        } finally {
            this.keyboardTarget = null;
        }
        return Clutter.EVENT_STOP;
    }

    addMenuItem(item, position) {
        super.addMenuItem(item, position);
        this.rows.splice(position ?? this.rows.length, 0, item);
        item.connect('key-focus-in', () => {
            this.focused = item;
            // GNOME also grabs key focus when the pointer enters a row.
            // Revealing a clipped row then moves the next row under the pointer.
            const event = Clutter.get_current_event?.();
            if (this.keyboardTarget !== item &&
                (!event || event.type() !== Clutter.EventType.KEY_PRESS))
                return;
            const box = item.get_allocation_box();
            this.actor.vadjustment.clamp_page(box.y1, box.y2);
        });
    }

    removeAll() {
        this.rows.length = 0;
        this.focused = null;
        this.actor.vadjustment.value = 0;
        super.removeAll();
    }
}

function wrapLabel(actor) {
    if (actor.clutter_text) {
        actor.clutter_text.line_wrap = true;
        actor.clutter_text.ellipsize = 0;
    }
}

function label(menu, text) {
    const row = new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false});
    menu.addMenuItem(row);
    return row.label;
}

export default class Computers extends Extension {
    returns = new Map();
    hybrid = new HybridWindows();
    hostIds = [];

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
        this.fitter = new ImportedWindows((pid, done) => {
            // No daemon activation or user notification for ordinary local windows.
            Gio.DBus.session.call(bus, path, iface, 'IsWaypipeClient', new GLib.Variant('(u)', [pid]),
                null, Gio.DBusCallFlags.NO_AUTO_START, 1500, this.cancel, (conn, result) => {
                    let owned = false;
                    try {
                        [owned] = conn.call_finish(result).deepUnpack();
                    } catch {
                        // Unknown owner: leave the window under Mutter's control.
                    }
                    done(owned);
                });
        });
        this.stopTilingWatch = watchTiling(Main.extensionManager, delegated => {
            const resume = this.fitter.delegated && !delegated;
            this.fitter.setDelegated(delegated);
            if (resume) {
                const open = this.windows();
                for (const win of this.hybrid.links.keys()) {
                    if (open.includes(win))
                        this.fitter.track(win);
                }
            }
        });
        this.fitter.start();
        this.bridge.windowStatus = () => this.fitter.delegated;
        this.bridge.hasWindow = app => {
            const tracker = Shell.WindowTracker.get_default();
            return global.get_window_actors().some(actor => {
                const win = actor.meta_window;
                return win && !win.is_skip_taskbar() && win.get_window_type() === Meta.WindowType.NORMAL &&
                    tracker.get_window_app(win)?.get_id() === app;
            });
        };
        this.views = new Map();
        this.operations = new Map();
        this.button = new PanelMenu.Button(0, _('Ordinateurs'));
        const panel = new St.BoxLayout({style_class: 'panel-status-menu-box'});
        this.button.add_child(panel);
        panel.add_child(new St.Icon({
            icon_name: 'computer-symbolic', style_class: 'system-status-icon',
            accessible_name: _('Ordinateurs'),
        }));
        this.returnLabel = new St.Label({y_align: Clutter.ActorAlign.CENTER, visible: false});
        panel.add_child(this.returnLabel);
        const menu = this.button.menu;
        this.status = label(menu, _('Ordinateurs'));
        this.status.add_style_class_name('dd-heading');
        this.inputShare = new InputShare(menu, panel);
        this.bridge.displayTransition = () => this.inputShare?.displayBlocked();
        this.bridge.onInput = (peer, pin) => this.inputShare.receive(peer, pin);
        this.initImports(menu);
        this.hostRows = new Map();
        this.list = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this.list);
        this.overviewToggle = new PopupMenu.PopupSwitchMenuItem(_('Cartes dans Activités'),
            this.settings.get_boolean('overview-cards'));
        const options = new PopupMenu.PopupSubMenuMenuItem(_('Options'), true);
        options.icon.icon_name = 'preferences-system-symbolic';
        this.sessionRestore = new SessionRestore(this.settings, options.menu, NavigationItem,
            ScrollSection, clean, bus, path, iface);
        this.inputShare.options(options.menu, this.settings, !this.lockPause, NavigationItem, this.pendingInput);
        this.lockPause = false;
        this.pendingInput = null;
        options.menu.addMenuItem(this.overviewToggle);
        this.corner = new Corner();
        this.gameRights = [];
        this.gamePointer = new GamePointer(this.settings, win => this.matchesGame(win));
        this.isolatedPointer = new IsolatedPointer(this.settings,
            (pid, done) => this.identifyIsolatedClient(pid, done, 'IsIsolatedPointerClient'),
            (pid, capture, done) => this.setIsolatedPointer(pid, capture, done));
        this.isolatedBounds = new IsolatedBounds((pid, done) => this.identifyIsolatedClient(pid, done));
        this.isolatedScale = new IsolatedScale((pid, done) => this.identifyIsolatedClient(pid, done),
            () => Boolean(this.restoreRequest), this.isolatedBounds,
            (pid, done) => this.identifyIsolatedGame(pid, done));
        this.corner.start(options.menu, this.settings);
        gameOptions(options.menu, this.settings, NavigationItem);
        options.menu.addAction(_('Ramener le jeu isolé sur l’écran principal'),
            () => this.restoreIsolatedGame());
        label(options.menu, _('Mode isolé · clic pour capturer, touche Windows (Super) pour libérer'));
        label(options.menu, _('Mode direct · Super + Maj + F11 pour libérer la souris'));
        this.overviewToggle.connect('toggled', (_item, enabled) => {
            this.settings.set_boolean('overview-cards', enabled);
            this.syncOverview();
        });
        this.syncOverview();
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        menu.addMenuItem(options);
        options.menu.addAction(_('Actualiser'), () => {
            this.refresh(true);
            this.screens.refresh();
        }, 'view-refresh-symbolic');
        options.menu.addAction(_('Gérer les ordinateurs'), () => this.openPreferences(), 'preferences-system-symbolic');
        Main.panel.addToStatusArea(this.uuid, this.button);
        menu.connect('open-state-changed', (_menu, open) => {
            if (open) {
                this.refresh();
                this.pollImports();
            } else if (!Main.overview?.visible) {
                this.endPoll();
            }
            if (!open && this.dirty && this.cancel && !this.cancel.is_cancelled()) {
                this.dirty = false;
                this.refresh();
            }
        });
        this.signal = Gio.DBus.session.signal_subscribe(bus, iface, null, path,
            null, Gio.DBusSignalFlags.NONE, (conn, sender, object, type, name, args) => {
                if (name === 'RevealWorkspace') {
                    this.reveal = args.deepUnpack();
                    if (menu.isOpen)
                        this.refresh();
                    else
                        menu.open();
                }
                if (name === 'HostsChanged') {
                    // Avoid destroying a pending list while its host becomes online.
                    if (menu.isOpen)
                        this.dirty = true;
                    else
                        this.refresh();
                }
                if (name === 'SearchLaunchFailed')
                    Main.notify(_('Ordinateurs'), describeError(new Error(args.deepUnpack()[0]), _));
                if (name === 'OperationChanged')
                    this.finish(...args.deepUnpack());
            });
        this.watch = Gio.bus_watch_name(Gio.BusType.SESSION, bus, Gio.BusNameWatcherFlags.AUTO_START,
            () => {
                this.serviceAttempt = 0;
                if (this.serviceTimer)
                    GLib.Source.remove(this.serviceTimer);
                this.serviceTimer = 0;
                this.refresh();
            }, () => {
                this.reveal = null;
                this.generation = null;
                this.stopImports();
                this.fitter.clear();
                this.cancelGameRestore();
                this.cancel.cancel();
                this.cancel = new Gio.Cancellable();
                this.returns.clear();
                this.updateReturns();
                this.hybrid.links.clear();
                this.link.sync([]);
                this.list.removeAll();
                this.status.text = _('Compagnon indisponible');
                this.reconnectService();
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
                let values;
                try {
                    values = connection.call_finish(result).deepUnpack();
                } catch (error) {
                    const code = Gio.DBusError.get_remote_error(error)?.split('.').pop() ?? 'UNKNOWN_OUTCOME';
                    if (method !== 'ListWorkspaces')
                        this.status.text = describeError(new Error(code), _);
                    onError?.(code);
                    return;
                }
                reply(...values);
            });
    }

    reconnectService() {
        if (this.serviceTimer || this.serviceAttempt >= 6)
            return;
        const seconds = Math.min(30, 2 ** this.serviceAttempt++);
        this.serviceTimer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, seconds, () => {
            this.serviceTimer = 0;
            this.refresh();
            return GLib.SOURCE_REMOVE;
        });
    }

    syncOverview() {
        if (this.overviewToggle.state) {
            this.activities ??= new Activities(this, clean);
        } else {
            this.activities?.destroy();
            this.activities = null;
        }
    }

    initImports(menu) {
        this.serviceAttempt = 0;
        this.auto = new WorkspaceImports(
            (id, done, fail) => this.call('ListWorkspaces', '(s)', [id], done, fail),
            () => this.drawImports(), () => GLib.get_monotonic_time() / 1000,
            (ms, callback) => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
                callback();
                return GLib.SOURCE_REMOVE;
            }), timer => GLib.Source.remove(timer));
        const controls = new PopupMenu.PopupMenuSection();
        this.screens = new Screens(controls, ScrollSection, NavigationItem, this.settings,
            () => this.gameWindows());
        this.screens.inputShare = this.inputShare;
        this.inputShare.checkDisplays = () => this.screens.retryUnknown();
        this.link = new DisplayLink(this, menu, NavigationItem);
        this.link.resume = new DisplayResume(this.link, runDisplay);
        this.bridge.onDisplay = (peer, ip, automatic) => this.link.receive(peer, ip, automatic);
        this.inputShare.setVirtual(this.screens.virtual);
        this.screens.onChange = () => {
            this.inputShare.setVirtual(this.screens.virtual);
            this.link.resume.observe(this.screens.connectors);
            this.link.draw();
        };
        menu.addMenuItem(controls);
        this.network = Gio.NetworkMonitor.get_default();
        this.networkSignal = this.network.connect('network-changed', () => {
            if (this.networkTimer)
                return;
            this.networkTimer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 2, () => {
                this.networkTimer = 0;
                this.refresh(true);
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    endPoll() {
        if (this.poll)
            GLib.Source.remove(this.poll);
        this.poll = 0;
    }

    pollImports() {
        if (this.poll || !(this.button.menu.isOpen || Main.overview?.visible))
            return;
        this.poll = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 15, () => {
            for (const entry of this.auto.entries.values()) {
                if (!entry.error && !entry.loading)
                    this.auto.fetch(entry);
            }
            return GLib.SOURCE_CONTINUE;
        });
    }

    stopImports() {
        this.activities?.clear();
        this.endPoll();
        if (this.serviceTimer)
            GLib.Source.remove(this.serviceTimer);
        this.serviceTimer = 0;
        this.auto?.stop();
        this.hostRows?.clear();
        if (this.networkTimer)
            GLib.Source.remove(this.networkTimer);
        this.networkTimer = 0;
    }

    drawImports() {
        this.activities?.draw();
        this.updateHostRows();
    }

    updateHostRows() {
        for (const [id, {sub, title, state}] of this.hostRows) {
            const entry = this.auto.entries.get(id);
            const online = entry ? Boolean(entry.data) : state === 'online';
            const status = online ? _('En ligne') : entry?.loading ? _('Connexion…') :
                entry?.timer ? _('Reconnexion automatique…') : '';
            const previous = this.returns.get(id);
            const back = previous && !previous.pending ? ' ↩' : '';
            sub.label.text = title + (status ? ' · ' + status : '') + back;
            sub.icon.icon_name = online ? 'network-transmit-receive-symbolic' : 'computer-symbolic';
        }
    }

    accessMessage(code) {
        return ({
            HOST_OFFLINE: _('Poste hors ligne'),
            SSH_REFUSED: _('Serveur SSH indisponible'),
            SSH_AUTH_DENIED: _('Clé SSH refusée. Vérifiez les accès entrants.'),
            HOST_KEY_CHANGED: _('Identité du serveur modifiée. Connexion bloquée.'),
            ROUTE_MISMATCH: _('Vérifiez le câble et l’interface locale.'),
            SESSION_LOCKED: _('Déverrouillez le poste distant.'),
            SHELL_UNAVAILABLE: _('Ouvrez la session GNOME distante.'),
            SESSION_BUS_UNAVAILABLE: _('Ouvrez la session GNOME distante.'),
            BRIDGE_UNAVAILABLE: _('Activez Ordinateurs sur le poste distant.'),
            DENIED: _('Autorisez le partage des bureaux sur le poste distant.'),
        })[code] ?? (code ? describeError(new Error(code), _) : _('Connexion indisponible'));
    }

    updateReturns() {
        this.returnLabel.text = '↩';
        this.returnLabel.visible = [...this.returns.values()].some(previous => !previous.pending);
        this.updateHostRows();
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
        if (ok && op.method === 'OpenView') {
            const profile = detail === 'PROFILE_OPENED';
            if (!profile && detail) {
                this.views.set(op.values[0], detail);
                this.refresh();
            }
            const message = profile
                ? _('Profil Remmina ouvert. Vérifiez que la fenêtre de retour est masquée avant de cliquer sur Connexion.')
                : detail.startsWith('sim-') ? _('Lancement simulé')
                : _('Connexion demandée. Vérifiez la session dans Remmina.');
            this.status.text = message;
            Main.notify(_('Ordinateurs'), clean(op.values[0]) + ' · ' + message);
            return;
        }
        const result = ok ? _('Terminé') : ['Launch', 'OpenView'].includes(op.method)
            ? describeError(new Error(detail || state), _) : clean(detail || state);
        this.status.text = result;
        if (op.method === 'Launch' && !ok)
            op.render?.(result);
        if (op.method === 'Launch' && ok) {
            const message = detail === 'WINDOW_REQUESTED'
                ? _('Sur le poste distant, choisissez la fenêtre à partager. Affichage en lecture seule.')
                : detail === 'SIMULATED' ? _('Lancement simulé') :
                _('Demande transmise à Waypipe. Affichage de la fenêtre non confirmé.');
            this.status.text = message;
            op.render?.(message);
            Main.notify(_('Ordinateurs'), clean(op.values[0]) + ' · ' + message);
        } else if (op.method === 'ActivateWorkspace') {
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
                this.updateReturns();
                const message = !ok ? result : verified
                    ? _('Bureau actif confirmé') : _('Activation non confirmée');
                this.status.text = message;
                const entry = this.auto.entries.get(host);
                if (entry) {
                    this.auto.remove(host);
                    this.auto.entries.set(host, {id: host, name: entry.name, activate: entry.activate,
                        failures: 0, timer: 0, last: this.auto.clock(), data: {session: current, revision, cards}});
                    this.drawImports();
                }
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
            if (method === 'Launch')
                render?.(_('Demande reçue par le compagnon'));
            // Recover a missed signal without repeating the operation.
            op.timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, method === 'Launch' ? 95 : 15, () => {
                op.timer = 0;
                this.call('Status', '(s)', [id], (state, detail) =>
                    this.finish(id, state === 'PENDING' ? 'UNKNOWN_OUTCOME' : state, detail),
                () => this.finish(id, 'UNKNOWN_OUTCOME', ''));
                return GLib.SOURCE_REMOVE;
            });
        }, code => {
            if (method === 'Launch') {
                this.status.text = describeError(new Error(code), _);
                render?.(this.status.text);
            }
            if (this.returns.get(values[0]) === pendingReturn)
                this.returns.delete(values[0]);
            Main.notify(_('Ordinateurs'), this.status.text);
        });
    }

    identifyIsolatedGame(pid, done) {
        this.identifyIsolatedClient(pid, done, 'IsIsolatedGameClient');
    }

    setIsolatedPointer(pid, capture, done) {
        const token = this.cancel;
        // A final release must survive the extension cancelling its work.
        Gio.DBus.session.call(bus, path, iface, 'SetIsolatedPointer',
            new GLib.Variant('(ub)', [pid, capture]), new GLib.VariantType('(s)'),
            Gio.DBusCallFlags.NO_AUTO_START, 1500, capture ? token : null, (conn, result) => {
                let status;
                try {
                    [status] = conn.call_finish(result).deepUnpack();
                } catch (error) {
                    // A timeout may hide a successful capture. Never blindly toggle.
                    status = error.matches?.(Gio.DBusError, Gio.DBusError.UNKNOWN_METHOD)
                        ? 'unavailable' : 'error';
                }
                if (this.cancel === token && !token.is_cancelled())
                    done(status);
            });
    }

    identifyIsolatedClient(pid, done, method = 'IsIsolatedClient') {
        const token = this.cancel;
        Gio.DBus.session.call(bus, path, iface, method,
            new GLib.Variant('(u)', [pid]), new GLib.VariantType('(b)'),
            Gio.DBusCallFlags.NO_AUTO_START, 1500, token, (conn, result) => {
                let owned = false;
                try {
                    [owned] = conn.call_finish(result).deepUnpack();
                } catch (error) {
                    // Earlier companions can only attest isolated games.
                    if (method !== 'IsIsolatedGameClient' && this.cancel === token && !token.is_cancelled() &&
                        error.matches?.(Gio.DBusError, Gio.DBusError.UNKNOWN_METHOD)) {
                        this.identifyIsolatedGame(pid, done);
                        return;
                    }
                }
                done(owned === true && this.cancel === token && !token.is_cancelled());
            });
    }

    cancelGameRestore() {
        const request = this.restoreRequest;
        if (request?.timer)
            GLib.Source.remove(request.timer);
        // Do not strand an authenticated window between the two steps on disable.
        request?.finish?.();
        this.restoreRequest = null;
    }

    restoreIsolatedGame() {
        this.cancelGameRestore();
        const token = this.cancel;
        if (!token || Main.sessionMode.currentMode !== 'user')
            return;
        // A title narrows the search only. Ordinary isolated apps also use KWin.
        const candidates = () => global.get_window_actors().map(actor => actor.meta_window)
            .filter(win => win && win.get_client_type() === Meta.WindowClientType.WAYLAND &&
                win.get_window_type() === Meta.WindowType.NORMAL && !win.get_transient_for() &&
                win.get_title()?.startsWith('KDE Wayland Compositor ') && win.get_pid() > 1);
        const windows = candidates();
        const ambiguous = () => Main.notify(_('Ordinateurs'),
            _('Impossible d’identifier un seul jeu isolé sur ce poste.'));
        if (!windows.length) {
            ambiguous();
            return;
        }
        const request = {timer: 0};
        this.restoreRequest = request;
        let pending = windows.length;
        const games = [];
        for (const win of windows) {
            const pid = win.get_pid();
            this.identifyIsolatedGame(pid, owned => {
                if (this.restoreRequest !== request)
                    return;
                if (this.cancel !== token || token.is_cancelled() || Main.sessionMode.currentMode !== 'user') {
                    this.restoreRequest = null;
                    return;
                }
                if (owned === true)
                    games.push([win, pid]);
                if (--pending)
                    return;
                if (games.length !== 1) {
                    this.restoreRequest = null;
                    ambiguous();
                    return;
                }
                const [game, originalPid] = games[0];
                const target = Main.layoutManager.primaryIndex;
                const valid = () => this.cancel === token && !token.is_cancelled() &&
                    Main.sessionMode.currentMode === 'user' && target === Main.layoutManager.primaryIndex &&
                    candidates().includes(game) && game.get_pid() === originalPid;
                if (!Number.isInteger(target) || target < 0 || !valid()) {
                    this.restoreRequest = null;
                    Main.notify(_('Ordinateurs'), _('Impossible de ramener le jeu sur l’écran principal.'));
                    return;
                }
                if (game.minimized)
                    game.unminimize();
                if (game.get_monitor() !== target)
                    game.move_to_monitor(target);
                Main.activateWindow(game);
                this.refreshGameFullscreen(request, game, target, valid);
            });
        }
    }

    refreshGameFullscreen(request, game, target, valid) {
        // KWin may retain the old scale even after reaching the primary output.
        // Give Mutter time to configure each transition, only on explicit request.
        const afterConfigure = callback => {
            request.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
                request.timer = 0;
                if (this.restoreRequest === request)
                    callback();
                if (!request.timer && this.restoreRequest === request)
                    this.restoreRequest = null;
                return GLib.SOURCE_REMOVE;
            });
        };
        afterConfigure(() => {
            if (!valid() || game.get_monitor() !== target)
                return;
            if (!game.is_fullscreen()) {
                game.make_fullscreen();
                return;
            }
            this.isolatedBounds.begin(game);
            request.finish = () => {
                request.finish = null;
                try {
                    if (!valid())
                        return;
                    if (game.get_monitor() !== target)
                        game.move_to_monitor(target);
                    game.make_fullscreen();
                } finally {
                    // Also release the temporary clip if the client closed.
                    this.isolatedBounds.end(game);
                }
            };
            game.unmake_fullscreen();
            if (request.finish)
                afterConfigure(request.finish);
        });
    }

    matchesGame(win, permissions = this.gameRights) {
        const classes = [win.get_wm_class?.(), win.get_gtk_application_id?.()];
        const title = win.get_title();
        return permissions.some(right =>
            (right.startsWith('game.class:') && classes.some(value =>
                value && right.slice('game.class:'.length).toLowerCase() === value.toLowerCase())) ||
            (right.startsWith('game.title:') && title &&
                right.slice('game.title:'.length).toLowerCase() === title.toLowerCase()));
    }

    gameWindows(permissions = this.gameRights) {
        // A match is useful for restoring focus, never for authorizing launches.
        return global.get_window_actors().map(actor => actor.meta_window).filter(win =>
            win && win.get_window_type() === Meta.WindowType.NORMAL && this.matchesGame(win, permissions));
    }

    windows() {
        return global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null)
            .filter(window => !window.is_skip_taskbar());
    }

    localSpaces() {
        const manager = global.workspace_manager;
        return Array.from({length: manager.n_workspaces}, (_, i) => manager.get_workspace_by_index(i));
    }

    hybridMenu(host, results, valid) {
        const show = () => {
            if (!valid())
                return;
            results.removeAll();
            const windows = this.windows();
            this.hybrid.prune(windows, this.hostIds);
            if (this.fitter.delegated)
                label(results, _('Placement et taille gérés par O-Tiling'));
            label(results, _('Fenêtres locales associées manuellement'));
            for (const [window, owner] of this.hybrid.links) {
                if (owner !== host)
                    continue;
                const text = clean(window.get_title() || _('Sans titre'));
                results.addMenuItem(new NavigationItem(text, () => {
                    if (!valid())
                        return;
                    results.removeAll();
                    const live = () => valid() && this.hybrid.links.get(window) === host &&
                        this.windows().includes(window);
                    if (!live())
                        return show();
                    label(results, text);
                    results.addAction(_('Afficher la fenêtre'), () => {
                        if (live())
                            Main.activateWindow(window);
                    });
                    for (const [index, space] of this.localSpaces().entries()) {
                        if (space === window.get_workspace() || window.is_on_all_workspaces())
                            continue;
                        results.addMenuItem(new NavigationItem(
                            _('Déplacer vers le bureau local') + ' ' + (index + 1), () => {
                                if (live() && this.localSpaces()[index] === space)
                                    this.hybrid.move(host, window, this.windows(), space, this.localSpaces());
                                show();
                            }));
                    }
                    const monitors = [...Main.layoutManager.monitors];
                    for (const monitor of monitors) {
                        if (monitor.index === window.get_monitor())
                            continue;
                        results.addMenuItem(new NavigationItem(
                            _('Déplacer vers l’écran local') + ' ' + (monitor.index + 1), () => {
                                if (live() && Main.layoutManager.monitors.includes(monitor))
                                    window.move_to_monitor(monitor.index);
                                show();
                            }));
                    }
                    results.addMenuItem(new NavigationItem(_('Dissocier sans fermer'), () => {
                        if (live()) {
                            this.hybrid.links.delete(window);
                            this.fitter.forget(window);
                        }
                        show();
                    }));
                    results.addMenuItem(new NavigationItem(_('Retour'), show));
                }));
            }
            results.addMenuItem(new NavigationItem(_('Associer une fenêtre'), () => {
                if (!valid())
                    return;
                results.removeAll();
                label(results, _('Choisissez vous-même la fenêtre Waypipe'));
                results.addMenuItem(new NavigationItem(_('Annuler'), show));
                for (const window of this.windows()) {
                    if (this.hybrid.links.has(window))
                        continue;
                    const title = clean(window.get_title() || _('Sans titre'));
                    const number = this.localSpaces().indexOf(window.get_workspace()) + 1;
                    const description = number ? title + ' · ' + _('Bureau local') + ' ' + number : title;
                    results.addMenuItem(new NavigationItem(description, () => {
                        if (!valid())
                            return;
                        results.removeAll();
                        label(results, clean(host) + ' · ' + description);
                        results.addMenuItem(new NavigationItem(_('Annuler'), show));
                        results.addMenuItem(new NavigationItem(_('Associer cette fenêtre'), () => {
                            if (valid() && this.hybrid.assign(host, window, this.windows()))
                                this.fitter.track(window);
                            show();
                        }));
                    }));
                }
            }));
        };
        show();
    }

    refresh(force = false) {
        const generation = this.generation = {};
        this.call('GetSnapshot', '(t)', [0], (_revision, hosts) => {
            if (generation !== this.generation)
                return;
            this.hostRows.clear();
            this.auto.sync(hosts, force);
            this.pollImports();
            const rules = [...new Set(hosts.flatMap(row => row[3])
                .filter(right => right.startsWith('game.class:') || right.startsWith('game.title:')))];
            if (rules.length !== this.gameRights.length || rules.some(rule => !this.gameRights.includes(rule))) {
                this.gameRights = rules;
                this.gamePointer?.sync();
            }
            this.link.sync(hosts);
            this.hostIds = hosts.filter(row => row[3].includes('app.prepare')).map(row => row[0]);
            for (const [window, owner] of this.hybrid.links) {
                if (!this.hostIds.includes(owner))
                    this.hybrid.links.delete(window);
            }
            for (const host of this.returns.keys()) {
                if (!hosts.some(([key, , , rights]) => key === host &&
                    rights.includes('workspaces.list') && rights.includes('workspace.activate')))
                    this.returns.delete(host);
            }
            this.updateReturns();
            this.list.removeAll();
            const reveal = this.reveal;
            this.reveal = null;
            this.status.text = hosts.length ? _('Ordinateurs') + ' · ' + hosts.length : _('Aucun hôte configuré');
            if (!hosts.length)
                this.list.addAction(_('Ajouter un ordinateur…'), () => this.openPreferences());
            for (const [id, name, state, permissions] of hosts) {
                const route = permissions.find(p => p.startsWith('route:'))?.slice(6) ?? '?';
                const title = clean(name) + ' · ' + (route === 'lan' ? _('Réseau local') : clean(route));
                const sub = new PopupMenu.PopupSubMenuMenuItem(title, true);
                this.hostRows.set(id, {sub, title, state});
                sub.label.add_style_class_name('dd-machine');
                this.list.addMenuItem(sub);
                const menu = sub.menu;
                if (route === 'lan')
                    this.inputShare.addHost(menu, id);
                this.link.addHost(menu, id);
                const results = new ScrollSection(0.46);
                // PopupSubMenu estimates overflow before ListApps returns. Keep
                // the outer controls reachable if several sections are expanded.
                menu.connect('open-state-changed', (_menu, open) => {
                    if (open)
                        menu.actor.vscrollbar_policy = St.PolicyType.AUTOMATIC;
                });
                const pages = [];
                let current;
                const load = (apps, cursor = '', destination = null) => {
                    current = {};
                    const request = current;
                    results.removeAll();
                    label(results, _('Chargement…'));
                    const isCurrent = () => generation === this.generation && request === current;
                    const ready = () => {
                        if (!isCurrent())
                            return false;
                        results.removeAll();
                        return true;
                    };
                    if (apps) {
                        this.call('ListApps', '(sss)', [id, '', cursor], (items, next) => {
                            if (!ready())
                                return;
                            if (pages.length)
                                results.addMenuItem(new NavigationItem(_('Page précédente'), () =>
                                    load(true, pages.pop())));
                            if (!items.length)
                                label(results, _('Aucune application'));
                            if (!permissions.includes('app.prepare') && items.length)
                                results.addAction(_('Configurer le lancement Waypipe…'), () => this.openPreferences());
                            for (const [app, text] of items) {
                                if (!permissions.includes('app.prepare')) {
                                    results.addMenuItem(new PopupMenu.PopupMenuItem(
                                        clean(text) + ' · ' + _('Catalogue uniquement'),
                                        {activate: false, can_focus: true, hover: false}));
                                    continue;
                                }
                                results.addMenuItem(new NavigationItem(clean(text), () => {
                                    if (!ready())
                                        return;
                                    const profile = this.settings.get_string('profile');
                                    label(results, clean(text) + ' · ' + clean(id));
                                    label(results, 'Waypipe · ' + clean(route) + ' · ' + clean(profile));
                                    wrapLabel(label(results, _('Les deux modes demandent H.264 pour les images DMA-BUF compatibles.')));
                                    label(results, _('Une coupure peut fermer la fenêtre et perdre les modifications.'));
                                    const cancel = new NavigationItem(_('Annuler'), () => load(true, cursor));
                                    results.addMenuItem(cancel);
                                    cancel.grab_key_focus();
                                    let sent = false;
                                    const supportsGame = rights => rights.some(right =>
                                        right.startsWith('game.app:') &&
                                        right.slice('game.app:'.length).toLowerCase() === app.toLowerCase());
                                    const safeTarget = rights => {
                                        if (supportsGame(rights))
                                            return rights.includes('game.modes') && rights.includes('game.isolated')
                                                ? 'game-isolated' : null;
                                        return rights.includes('app.isolated') && rights.includes('app.safe')
                                            ? 'app-isolated' : null;
                                    };
                                    const canShare = rights => rights.includes('window.share') &&
                                        rights.includes('view.open');
                                    const target = safeTarget(permissions);
                                    let pointer = null;
                                    let captureRequested = false;
                                    if (target === 'app-isolated' && permissions.includes('app.pointer')) {
                                        pointer = new PopupMenu.PopupSwitchMenuItem(
                                            _('Capturer la souris en mode isolé'), false);
                                        pointer.connect('toggled', (_row, state) => captureRequested = state);
                                        results.addMenuItem(pointer);
                                        wrapLabel(label(results, _('Avec « Jeux · retenir la souris », lance une nouvelle session. Cliquez pour capturer, appuyez sur Super pour libérer.')));
                                    }
                                    let existing = false;
                                    if (canShare(permissions)) {
                                        const share = new PopupMenu.PopupSwitchMenuItem(
                                            _('Fenêtre déjà ouverte uniquement'), false);
                                        share.connect('toggled', (_row, state) => {
                                            existing = state;
                                            if (pointer) {
                                                pointer.setSensitive(!existing);
                                                if (existing) {
                                                    captureRequested = false;
                                                    pointer.setToggleState(false);
                                                }
                                            }
                                        });
                                        results.addMenuItem(share);
                                        wrapLabel(label(results, _('Si une fenêtre est détectée, choisissez-la sur le poste distant. Lecture seule, sans relancer l’application.')));
                                    }
                                    const launch = target => {
                                        if (sent || !ready())
                                            return;
                                        sent = true;
                                        const mirrorOnly = existing;
                                        const capture = target === 'app-isolated' && !mirrorOnly && captureRequested;
                                        const progress = label(results, _('Demande en cours…'));
                                        wrapLabel(progress);
                                        const update = message => {
                                            if (isCurrent())
                                                progress.text = message;
                                        };
                                        this.call('GetSnapshot', '(t)', [0], (_rev, latest) => {
                                            if (!isCurrent())
                                                return;
                                            const rights = latest.find(row => row[0] === id)?.[3] ?? [];
                                            if (!rights.includes('app.prepare') || !rights.includes('route:' + route))
                                                return update(_('Droits ou réseau modifiés'));
                                            if (target !== 'current' && safeTarget(rights) !== target)
                                                return update(_('Le mode isolé n’est plus disponible sur ce poste.'));
                                            if (capture) {
                                                if (!rights.includes('app.pointer'))
                                                    return update(_('Capture indisponible. Rouvrez la liste des applications.'));
                                                target = 'app-isolated-pointer';
                                            } else if (canShare(permissions) && (mirrorOnly || !supportsGame(permissions))) {
                                                if (!canShare(rights))
                                                    return update(_('Droits ou réseau modifiés'));
                                                const mode = target === 'current' ? 'direct' : 'isolated';
                                                if (mode === 'isolated' && !rights.includes('app.isolated'))
                                                    return update(_('Le mode isolé n’est plus disponible sur ce poste.'));
                                                target = (mirrorOnly ? 'window-' : 'prefer-') + mode;
                                            }
                                            this.run('Launch', '(sssss)', [id, app, profile, target], update);
                                        }, code => update(describeError(new Error(code), _)));
                                    };
                                    results.addMenuItem(new NavigationItem(_('Normal · Waypipe'), () => launch('current')));
                                    const safeTitle = _('Compatibilité accrue · plein écran isolé sans MangoHud');
                                    if (target) {
                                        const safe = new NavigationItem(safeTitle, () => launch(target));
                                        wrapLabel(safe.label);
                                        results.addMenuItem(safe);
                                        if (target === 'game-isolated') {
                                            wrapLabel(label(results, _('Quittez le jeu et Steam avant de changer de mode.')));
                                            wrapLabel(label(results, _('Avec « retenir la souris », cliquez dans le jeu pour contrôler la caméra. Appuyez sur Windows (Super) pour libérer la souris.')));
                                        } else if (!canShare(permissions)) {
                                            wrapLabel(label(results, _('Fermez d’abord les instances ouvertes sur le poste distant.')));
                                        }
                                    } else {
                                        wrapLabel(label(results, safeTitle));
                                        wrapLabel(label(results, _('Compatibilité accrue indisponible. Vérifiez le compagnon local et KWin.')));
                                    }
                                    if (supportsGame(permissions)) {
                                        for (const win of this.gameWindows(permissions)) {
                                            const title = _('Afficher le jeu et lui rendre le focus souris') + ' · ' + clean(win.get_title() || text);
                                            results.addMenuItem(new NavigationItem(title, () => {
                                                if (sent || !ready())
                                                    return;
                                                if (!this.gameWindows(permissions).includes(win))
                                                    return load(true, cursor);
                                                sent = true;
                                                this.button.menu.close();
                                                if (win.minimized)
                                                    win.unminimize();
                                                Main.activateWindow(win);
                                            }));
                                        }
                                    }
                                }));
                            }
                            if (next)
                                results.addMenuItem(new NavigationItem(_('Page suivante'), () => {
                                    pages.push(cursor);
                                    load(true, next);
                                }));
                        }, code => {
                            if (ready()) {
                                label(results, describeError(new Error(code), _));
                                results.addAction(_('Gérer les ordinateurs'), () => this.openPreferences());
                            }
                        });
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

                            this.updateReturns();
                            const choose = (title, key, text, returning) => {
                                const item = new NavigationItem(title, () => {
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
                                                this.updateReturns();
                                                this.run('ActivateWorkspace', '(sssts)',
                                                    [id, session, key, revision], render, returning ? null : source);
                                            }, stale);
                                        }, stale);
                                    }));
                                    cancel.grab_key_focus();
                                });
                                results.addMenuItem(item);
                                return item;
                            };
                            if (canReturn)
                                choose(_('Revenir au bureau précédent'), origin[0], origin[1], true);
                            let selection;
                            for (const [key, text, active, count] of cards) {
                                const title = `${clean(text)} · ${count} ${_('fenêtre(s) propre(s) au bureau')}`;
                                const item = active || !canChange || !source
                                    ? label(results, active ? title + ' · ' + _('actif') : title)
                                    : choose(title, key, text, canReturn && key === origin[0]);
                                if (destination && destination[1] === session && destination[2] === key)
                                    selection = item;
                            }
                            if (destination?.[2]) {
                                if (selection instanceof NavigationItem && (!destination[3] ||
                                    (canReturn && previous === destination[3])))
                                    selection.activate();
                                else if (!selection)
                                    label(results, _('Bureau recherché indisponible. Liste actualisée.'));
                                destination = null;
                            }
                        };
                        this.call('ListWorkspaces', '(s)', [id], render, code => {
                            if (ready())
                                label(results, this.accessMessage(code));
                        });
                    }
                };
                for (const [text, apps] of [[_('Applications'), true], [_('Bureaux'), false]]) {
                    if (!permissions.includes(apps ? 'catalog.list' : 'workspaces.list'))
                        continue;
                    const item = new NavigationItem(text, () => {
                        pages.length = 0;
                        load(apps);
                    });
                    item.insert_child_at_index(new St.Icon({icon_name: apps ?
                        'view-app-grid-symbolic' : 'view-grid-symbolic', style_class: 'popup-menu-icon'}), 1);
                    menu.addMenuItem(item);
                }
                if (permissions.includes('app.prepare')) {
                    menu.addMenuItem(new NavigationItem(_('Fenêtres Waypipe'), () => {
                        const request = current = {};
                        this.hybridMenu(id, results, () => generation === this.generation && request === current);
                    }));
                }
                menu.addMenuItem(results);
                if (route === 'lan')
                    menu.addAction(_('Mesurer le débit · 2 s'), () => measureLink(id, this.cancel), 'network-wired-symbolic');
                if (reveal?.[0] === id && permissions.includes('workspaces.list')) {
                    menu.open();
                    load(false, '', reveal);
                }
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
                    menu.addAction(_('Voir · Remmina'), () => {
                        if (generation !== this.generation)
                            return;
                        const source = this.settings.get_string('source').trim();
                        this.run('OpenView', '(ssss)', [id, 'remmina-target', source]);
                    });
                }
            }
            this.updateHostRows();
        }, () => {
            if (generation !== this.generation)
                return;
            this.gameRights = [];
            this.gamePointer?.sync();
            this.status.text = _('Compagnon indisponible');
            this.reconnectService();
        });
    }

    disable() {
        this.lockPause = Boolean(Main.sessionMode?.isLocked || Main.sessionMode?.currentMode === 'unlock-dialog');
        this.sessionRestore?.destroy();
        this.sessionRestore = null;
        this.pendingInput = this.lockPause ? this.inputShare?.pendingStartup() : null;
        this.inputShare?.destroy();
        this.inputShare = null;
        this.cancelGameRestore();
        this.isolatedScale?.destroy();
        this.isolatedScale = null;
        this.isolatedBounds?.destroy();
        this.isolatedBounds = null;
        this.isolatedPointer?.destroy();
        this.isolatedPointer = null;
        this.gamePointer?.destroy();
        this.gamePointer = null;
        this.gameRights = [];
        this.corner?.destroy();
        this.corner = null;
        this.stopTilingWatch?.();
        this.stopTilingWatch = null;
        this.fitter?.destroy();
        this.fitter = null;
        this.stopImports();
        this.link?.destroy();
        this.link = this.overviewToggle = null;
        this.screens?.destroy();
        this.screens = null;
        this.activities?.destroy();
        this.activities = null;
        if (this.networkSignal)
            this.network.disconnect(this.networkSignal);
        this.networkSignal = 0;
        this.network = this.auto = null;
        this.reveal = null;
        this.cancel?.cancel();
        this.returns.clear();
        this.hybrid.links.clear();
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
        this.hostRows?.clear();
        this.returnLabel = null;
        this.operations = this.views = this.cancel = null;
    }
}
