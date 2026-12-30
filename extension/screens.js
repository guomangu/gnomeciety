import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import {remember, restore, profile, keep, planProfile} from './layoutMemory.js';
import {plan} from './placement.js';
import {panelTrial} from './panelTrial.js';
import {WindowRecovery} from './windowRecovery.js';
import {RetiredDisplay} from './retiredDisplay.js';
import {VirtualPanel} from './virtualPanel.js';
import {ChatWindowScale} from './chatWindowScale.js';
import {layout} from './topology.js';

const service = 'org.gnome.Mutter.DisplayConfig';
const path = '/org/gnome/Mutter/DisplayConfig';

function request(method, args, token) {
    return new Promise((resolve, reject) => {
        Gio.DBus.session.call(service, path, service, method, args, null,
            Gio.DBusCallFlags.NONE, 5000, token, (connection, result) => {
                try {
                    resolve(connection.call_finish(result).deepUnpack());
                } catch (error) {
                    reject(error);
                }
            });
    });
}

export async function place(snapshot, connector, side, token, call = request) {
    const state = await call('GetCurrentState', null, token);
    if (state[0] !== snapshot[0] || token.is_cancelled())
        throw new Error('STALE');
    const rows = plan(state, connector, side);
    await applyRows(state, rows, token, call, false, () => true);
}

function virtualConnectors(state) {
    return state[2].flatMap(row => row[5].map(spec => spec[0]))
        .filter(name => /^Meta-\d+$/.test(name)).sort().join(',');
}

export async function restoreLayout(state, saved, token, valid, call = request) {
    if (token.is_cancelled() || !valid())
        return;
    const rows = restore(state, saved);
    if (rows)
        await applyRows(state, rows, token, call, true, valid);
}

async function applyRows(state, rows, token, call, temporary, valid, beforeWrite = null) {
    // Keep the current monitor-specific choices when Mutter exposes them.
    for (const row of rows) {
        const [name, , opts] = row[5][0];
        const physical = state[1].find(([[id]]) => id === name)[2];
        for (const key of ['color-mode', 'underscanning']) {
            if (physical[key] && !opts[key])
                opts[key] = physical[key];
        }
    }
    const props = {};
    if (state[3]['supports-changing-layout-mode']?.unpack() && state[3]['layout-mode'])
        props['layout-mode'] = state[3]['layout-mode'];
    // Automatic restoration never replaces GNOME's persistent configuration.
    for (const method of [0, temporary ? 1 : 2]) {
        if (token.is_cancelled() || !valid())
            return;
        if (method === 1) {
            const live = await call('GetCurrentState', null, token);
            if (live[0] !== state[0])
                throw new Error('STALE');
        }
        if (token.is_cancelled() || !valid())
            return;
        const args = new GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', [state[0], method, rows, props]);
        if (method !== 0)
            beforeWrite?.();
        await call('ApplyMonitorsConfig', args, token);
    }
}

function note(menu, text, style = 'dd-caption') {
    const item = new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false});
    item.label.add_style_class_name(style);
    item.label.clutter_text.line_wrap = true;
    item.label.clutter_text.ellipsize = 0;
    menu.addMenuItem(item);
    return item.label;
}

function diagram(menu, outputs) {
    const s = St.ThemeContext.get_for_stage(global.stage).scale_factor;
    const width = 272 * s, height = 112 * s;
    const row = new PopupMenu.PopupBaseMenuItem({reactive: false, can_focus: false});
    const canvas = new St.Widget({width, height, x_align: Clutter.ActorAlign.CENTER, x_expand: true});
    const w = Math.max(...outputs.map(o => o.x + o.width));
    const h = Math.max(...outputs.map(o => o.y + o.height));
    const k = Math.min(width / w, height / h);
    for (const o of outputs) {
        const title = o.names.join(' + ');
        const box = new St.Bin({style_class: o.virtual ? 'dd-monitor dd-virtual' : 'dd-monitor',
            accessible_name: title + ' ' + o.width + ' × ' + o.height,
            child: new St.Label({text: (o.primary ? '★ ' : '') + title})});
        box.set_size(Math.max(1, o.width * k - 3 * s), Math.max(1, o.height * k - 3 * s));
        box.set_position((width - w * k) / 2 + o.x * k, (height - h * k) / 2 + o.y * k);
        box.clip_to_allocation = true;
        canvas.add_child(box);
    }
    row.add_child(canvas);
    menu.addMenuItem(row);
}

export function matchMonitor(output, monitors) {
    return monitors.find(m => m.x === output.x && m.y === output.y &&
        m.width === output.width && m.height === output.height);
}

// Read fresh settings on each menu opening. Never change another extension
// during startup, monitor hotplug or session restoration.
function workspaceActions(menu, mutter) {
    const primary = 'workspaces-only-on-primary';
    function offer(label, settings, key, read, write, current = () => true) {
        if (!settings.is_writable(key))
            return;
        const before = read();
        menu.addAction(label, () => {
            try {
                if (current() && read() === before && settings.is_writable(key) && write())
                    return;
            } catch {
                // The provider can disappear between opening and activation.
            }
            Main.notify(_('Écrans'), _('Action indisponible sur ce poste'));
        });
    }

    const limited = mutter.get_boolean(primary);
    note(menu, limited ? _('Les fenêtres secondaires restent visibles sur tous les bureaux.') :
        _('Les bureaux couvrent tous les écrans.'));
    offer(limited ? _('Étendre les bureaux à tous les écrans') : _('Limiter les bureaux à l’écran principal'),
        mutter, primary, () => mutter.get_boolean(primary), () => mutter.set_boolean(primary, !limited));

    const uuid = 'vertical-workspaces@G-dH.github.com';
    const active = () => Main.extensionManager?.lookup(uuid)?.state === ExtensionState.ACTIVE;
    if (!active())
        return;
    try {
        const provider = Extension.lookupByUUID(uuid);
        const vs = provider?.getSettings();
        if (!vs)
            return;
        const valid = () => active() && Extension.lookupByUUID(uuid) === provider;
        const mode = 'ws-switcher-mode';
        if (vs.settings_schema.has_key(mode) && vs.get_int(mode) === 1) {
            note(menu, _('V-Shell change de bureau sur l’écran du pointeur.'));
            offer(_('V-Shell · Rétablir le changement global'), vs, mode,
                () => vs.get_int(mode), () => vs.set_int(mode, 0), valid);
        }
        const labels = 'show-wst-labels';
        const hover = 'show-wst-labels-on-hover';
        if (provider.metadata.version === 125 && vs.settings_schema.has_key(labels) &&
            vs.settings_schema.has_key(hover) && vs.get_int(labels) === 0 && vs.get_boolean(hover)) {
            offer(_('V-Shell · Désactiver le survol des étiquettes absentes'), vs, hover,
                () => vs.get_boolean(hover), () => vs.set_boolean(hover, false),
                () => valid() && vs.get_int(labels) === 0);
        }
    } catch {
        // Optional provider with a different schema.
    }
}

function floatingShortcut() {
    const uuid = 'o-tiling@oliwebd.github.com';
    if (!Main.extensionManager || Main.extensionManager.lookup(uuid)?.state !== ExtensionState.ACTIVE)
        return null;
    try {
        const settings = Extension.lookupByUUID(uuid)?.getSettings();
        if (!settings?.settings_schema.has_key('toggle-floating'))
            return null;
        const key = settings.get_strv('toggle-floating').find(k => k && k !== 'disabled');
        return key?.replace(/<([^>]+)>/g, '$1+');
    } catch {
        // Older versions may have different schemas or no accessible shortcut.
        return null;
    }
}

// Explicit, one-shot controls for the focused virtual-display window only.
// No grab, focus change, window tracking or attempt to override a tiler.
function addWindowActions(menu, outputs) {
    const display = global.display;
    const win = display.get_focus_window();
    const normal = () => win && win.get_window_type() === Meta.WindowType.NORMAL &&
        !win.minimized && !win.is_skip_taskbar() && !win.is_fullscreen() && !win.get_transient_for();
    if (!normal())
        return;

    const source = win.get_monitor();
    const monitors = Main.layoutManager.monitors;
    const output = outputs.find(o => o.virtual && o.names.length === 1 &&
        matchMonitor(o, monitors)?.index === source);
    if (!output)
        return;
    const target = matchMonitor(output, monitors);
    const maximized = win.is_maximized();
    const shortcut = floatingShortcut();
    if (shortcut)
        note(menu, _('O-Tiling · Basculer en mode flottant') + ' · ' + shortcut);
    const availableArea = () => {
        const area = win.get_work_area_for_monitor(source);
        return area && [area.x, area.y, area.width, area.height].every(Number.isSafeInteger) &&
            area.width > 0 && area.height > 0 && area.x >= output.x && area.y >= output.y &&
            area.x + area.width <= output.x + output.width &&
            area.y + area.height <= output.y + output.height ? area : null;
    };
    const stillFocused = expected => {
        const workspace = global.workspace_manager.get_active_workspace();
        const live = display.get_tab_list(Meta.TabList.NORMAL, workspace);
        return live.includes(win) && display.get_focus_window() === win && normal() &&
            win.get_monitor() === source && win.is_maximized() === expected &&
            matchMonitor(output, Main.layoutManager.monitors) === target;
    };
    const add = (title, icon, allowed, apply) => {
        if (!allowed())
            return;
        menu.addAction(title, () => {
            if (!stillFocused(maximized)) {
                Main.notify(_('Écrans'), _('Les écrans ont changé. Réessayez.'));
                return;
            }
            const current = allowed();
            if (current)
                apply(current);
            else
                Main.notify(_('Écrans'), _('Action indisponible sur ce poste'));
        }, icon);
    };
    add(_('Réduire'), 'window-minimize-symbolic', () => win.can_minimize(), () => win.minimize());
    if (maximized) {
        add(_('Restaurer'), 'window-restore-symbolic', () => win.can_maximize(), () => win.unmaximize());
    } else {
        add(_('Agrandir'), 'window-maximize-symbolic', () => win.can_maximize(), () => win.maximize());
        add(_('Ajuster à la zone utile'), 'view-fullscreen-symbolic',
            () => win.allows_move() && win.allows_resize() && availableArea(),
            area => win.move_resize_frame(false, area.x, area.y, area.width, area.height));
    }
    const resizeArea = () => win.allows_move() && win.allows_resize() && availableArea();
    add(_('Centrer à 80 %'), 'window-restore-symbolic',
        () => maximized ? win.can_maximize() && availableArea() : resizeArea(),
        () => {
            if (maximized)
                win.unmaximize();
            const area = stillFocused(false) && resizeArea();
            if (!area) {
                Main.notify(_('Écrans'), _('Action indisponible sur ce poste'));
                return;
            }
            const width = Math.max(1, Math.floor(area.width * 0.8));
            const height = Math.max(1, Math.floor(area.height * 0.8));
            win.move_resize_frame(false, area.x + Math.floor((area.width - width) / 2),
                area.y + Math.floor((area.height - height) / 2), width, height);
        });
}

function addMoves(menu, outputs, recovery) {
    const display = global.display;
    const win = display.get_focus_window();
    if (outputs.length < 2 || !win || win.get_window_type() !== Meta.WindowType.NORMAL ||
        win.is_skip_taskbar() || !win.allows_move())
        return;
    const app = Shell.WindowTracker.get_default().get_window_app(win)?.get_name() ?? _('Fenêtre active');
    for (const output of outputs) {
        const target = matchMonitor(output, Main.layoutManager.monitors);
        if (!target || target.index === win.get_monitor())
            continue;
        const source = win.get_monitor();
        const title = _('Déplacer') + ' ' + app + ' → ' + output.names.join(' + ');
        menu.addAction(title, () => {
            const live = display.get_tab_list(Meta.TabList.NORMAL, global.workspace_manager.get_active_workspace());
            if (!live.includes(win) || win.get_monitor() !== source || !win.allows_move() ||
                matchMonitor(output, Main.layoutManager.monitors) !== target) {
                Main.notify(_('Écrans'), _('Les écrans ont changé. Réessayez.'));
                return;
            }
            win.move_to_monitor(target.index);
            recovery?.schedule(win, 420, target.index);
        }, 'window-new-symbolic');
    }
}

export class Screens {
    constructor(menu, Section, Action, settings, gameWindows) {
        this.virtual = null;
        this.gameWindows = gameWindows;
        this.settings = settings;
        this.recovery = new WindowRecovery(settings);
        this.retired = new RetiredDisplay();
        this.virtualPanel = new VirtualPanel();
        this.chatWindowScale = new ChatWindowScale();
        this.Action = Action;
        this.item = new PopupMenu.PopupSubMenuMenuItem(_('Écrans'), true);
        this.item.icon.icon_name = 'video-display-symbolic';
        menu.addMenuItem(this.item);
        this.body = new Section(0.43);
        this.item.menu.addMenuItem(this.body);
        this.token = new Gio.Cancellable();
        const mutter = Gio.SettingsSchemaSource.get_default()?.lookup('org.gnome.mutter', true);
        if (mutter?.has_key('workspaces-only-on-primary'))
            this.mutter = new Gio.Settings({settings_schema: mutter});
        const schema = Gio.SettingsSchemaSource.get_default()?.lookup('org.gnome.desktop.remote-desktop.rdp', true);
        if (schema?.has_key('enable') && schema.has_key('screen-share-mode')) {
            this.rdp = new Gio.Settings({settings_schema: schema});
            this.changed = this.rdp.connect('changed', () => this.refresh());
        }
        this.monitor = Main.layoutManager.connect('monitors-changed', () => {
            this.recovery.invalidate();
            this.observe();
            this.refresh();
        });
        this.memorySignals = ['remember-layout', 'saved-layout', 'restore-sessions', 'layout-history'].map(key =>
            settings.connect('changed::' + key, () => {
                this.observe();
                this.refresh();
            }));
        this.observe();
        this.item.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this.refresh();
        });
        this.refresh();
    }

    cancelObservation() {
        this.observation = null;
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
    }

    observe() {
        this.cancelObservation();
        if (this.busy || this.trial || this.token.is_cancelled() || !this.settings.get_boolean('remember-layout'))
            return;
        const observation = this.observation = {};
        const saved = this.settings.get_string('saved-layout');
        const valid = () => this.observation === observation && !this.token.is_cancelled() &&
            !this.busy && !this.trial && this.settings.get_boolean('remember-layout') &&
            this.settings.get_string('saved-layout') === saved;
        const later = (delay, task) => {
            this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
                this.timer = 0;
                if (valid())
                    task().catch(() => {
                        // Ambiguous topology or stale serial: preserve the last known layout.
                    });
                return GLib.SOURCE_REMOVE;
            });
        };
        later(1600, async () => {
            const state = await request('GetCurrentState', null, this.token);
            if (!valid())
                return;
            const signature = virtualConnectors(state);
            const attached = this.signature !== undefined && this.signature !== signature;
            const manual = this.manual;
            this.manual = false;
            this.signature = signature;
            if (this.settings.get_boolean('restore-sessions') && this.peerKey) {
                // Do not guess which host owns an unidentified virtual output.
                if (signature && signature.split(',').some(name => !this.peerKey(name))) {
                    this.profileKey = null;
                    return;
                }
                const snapshot = profile(state, this.peerKey);
                const changed = this.profileKey !== snapshot.key;
                this.profileKey = snapshot.key;
                const history = this.settings.get_strv('layout-history');
                if (changed && !manual) {
                    const rows = planProfile(state, snapshot, history);
                    if (rows) {
                        await this.applyProfile(state, rows, valid);
                        return;
                    }
                }
                if (!history.includes(snapshot.text)) {
                    later(22000, async () => {
                        const live = await request('GetCurrentState', null, this.token);
                        if (valid() && live[0] === state[0] &&
                            profile(live, this.peerKey).text === snapshot.text)
                            this.storeLayout(live);
                    });
                }
                return;
            }
            const snapshot = remember(state);
            if (attached && saved && !manual) {
                await restoreLayout(state, saved, this.token, valid);
                return;
            }
            // Allow GNOME's confirmation countdown to expire before learning changes.
            if (snapshot !== saved) {
                later(22000, async () => {
                    const live = await request('GetCurrentState', null, this.token);
                    if (valid() && live[0] === state[0] && remember(live) === snapshot)
                        this.settings.set_string('saved-layout', snapshot);
                });
            }
        });
    }

    async applyProfile(state, rows, valid, call = request) {
        // Changing physical geometry also invalidates EIS pointer barriers.
        // If a remote display is present the connection already owns the pause.
        const input = this.inputShare;
        if (!input || input.virtual === null || input.transition || input.waitDisplay)
            return;
        if (virtualConnectors(state)) {
            if (input.virtual && !input.session && !input.draining)
                await applyRows(state, rows, this.token, call, true, valid);
            return;
        }
        if (input.virtual)
            return;
        try {
            if (await input.pauseForDisplay())
                await applyRows(state, rows, this.token, call, true, valid);
        } finally {
            input.finishDisplay();
        }
    }

    storeLayout(state) {
        if (this.peerKey && this.settings.get_boolean('restore-sessions')) {
            const history = this.settings.get_strv('layout-history');
            return this.settings.set_strv('layout-history', keep(history, profile(state, this.peerKey)));
        }
        return this.settings.set_string('saved-layout', remember(state));
    }

    memoryActions(menu, state) {
        const settings = this.settings;
        const enabled = settings.get_boolean('remember-layout');
        menu.addAction(enabled ? _('Désactiver la mémorisation') : _('Mémoriser la disposition'),
            () => settings.set_boolean('remember-layout', !enabled));
        if (settings.get_string('saved-layout') || settings.get_strv('layout-history').length) {
            menu.addAction(_('Oublier la disposition'), () => {
                settings.set_boolean('remember-layout', false);
                settings.set_string('saved-layout', '');
                settings.set_strv('layout-history', []);
            });
        }
        if (state && enabled) {
            menu.addAction(_('Retenir cette disposition'), async () => {
                const observation = this.observation;
                try {
                    const live = await request('GetCurrentState', null, this.token);
                    if (!this.token.is_cancelled() && this.observation === observation &&
                        !this.busy && !this.trial && settings.get_boolean('remember-layout') && state[0] === live[0] &&
                        this.storeLayout(live))
                        return;
                } catch {
                    // The menu may have outlived this configuration.
                }
                if (!this.token.is_cancelled())
                    Main.notify(_('Écrans'), _('Les écrans ont changé. Réessayez.'));
            });
        }
    }

    // The display and input controllers may both be waiting at login.
    // Reuse the query so neither invalidates the other's slow D-Bus reply.
    retryUnknown() {
        if (this.virtual === null && !this.checking && !this.token.is_cancelled())
            this.refresh();
    }

    async refresh() {
        this.checking = true;
        const seq = this.seq = {};
        let state;
        try {
            state = await request('GetCurrentState', null, this.token);
        } catch {
            state = null;
        }
        if (this.token.is_cancelled() || this.seq !== seq)
            return;
        this.checking = false;
        // A Shell reload is not a new attachment. Track short disconnects too.
        if (state) {
            const current = virtualConnectors(state);
            this.virtualPanel.update(state[2]);
            if (!current || this.signature === undefined || !this.settings.get_boolean('remember-layout'))
                this.signature = current;
        }
        this.draw(state);
    }

    showAddress(label) {
        const seq = this.seq;
        const flags = Gio.SubprocessFlags;
        try {
            const child = Gio.Subprocess.new(['distributed-desktops', 'screen-addresses'],
                flags.STDOUT_PIPE | flags.STDERR_SILENCE);
            child.communicate_utf8_async(null, this.token, (proc, result) => {
                try {
                    const [, raw] = proc.communicate_utf8_finish(result);
                    if (this.token.is_cancelled() || seq !== this.seq || !proc.get_successful())
                        return;
                    const entries = JSON.parse(raw).destinations.filter(row =>
                        /^[a-zA-Z0-9_.:-]{1,128}$/.test(row.peer) && /^[0-9.]{7,15}$/.test(row.address));
                    if (entries.length)
                        label.text += '\n' + entries.map(row => row.peer + ' → ' + row.address).join('\n');
                } catch {
                    // If route information is unavailable, keep the setup instructions.
                }
            });
        } catch {
            // A standalone Shell installation may lack the local companion.
        }
    }

    open(...args) {
        try {
            Gio.Subprocess.new(args, Gio.SubprocessFlags.NONE);
        } catch {
            Main.notify(_('Écrans'), _('Action indisponible sur ce poste'));
        }
    }

    draw(state) {
        const menu = this.body;
        const outputs = state ? layout(state) : [];
        const remote = outputs.filter(o => o.virtual);
        const target = remote[0]?.names[0];
        this.recovery?.update(outputs);
        this.mixedScale = !!state && new Set(state[2].map(row => row[2])).size > 1;
        this.serial = state?.[0];
        this.connectors = state ? virtualConnectors(state).split(',').filter(Boolean) : null;
        this.virtual = state ? Boolean(virtualConnectors(state)) : null;
        this.onChange?.();
        const title = outputs.length ? _('Écrans') + ' · ' + outputs.length : _('Écrans');
        this.item.label.text = remote.some(o => o.names.length === 1) && outputs.length > 1
            ? title + ' · ' + _('Étendu') : title;
        menu.removeAll();
        if (outputs.length)
            diagram(menu, outputs);
        else
            note(menu, _('Disposition indisponible'));
        if (this.trial) {
            if (this.trialTimer)
                menu.addAction(_('Prolonger jusqu’à la fermeture du jeu'), () => {
                    const games = this.gameWindows();
                    if (games.length !== 1 || !this.holdForGame(games[0]))
                        Main.notify(_('Écrans'), _('Ouvrez une seule fenêtre de jeu reconnue avant de prolonger.'));
                    else
                        this.refresh();
                });
            menu.addAction(_('Rétablir l’écran interne'), () => this.endTrial());
        } else if (this.mixedScale) {
            note(menu, _('Échelles différentes. Le plein écran peut être instable.'));
            if (panelTrial(state))
                menu.addAction(_('Désactiver l’écran interne pendant 2 minutes'), () => this.beginTrial(state));
        }
        if (outputs.length > 1 && this.mutter)
            workspaceActions(menu, this.mutter);
        if (outputs.length && this.recovery) {
            const win = global.display.get_focus_window();
            if (this.recovery.target(win)) {
                menu.addAction(_('Ramener la fenêtre dans l’écran'), () => {
                    if (global.display.get_focus_window() === win)
                        this.recovery.recover(win);
                }, 'window-restore-symbolic');
            }
            const key = 'recover-titlebars';
            const toggle = new PopupMenu.PopupSwitchMenuItem(_('Garder les fenêtres sur un seul écran'),
                this.settings.get_boolean(key));
            toggle.connect('toggled', (_row, enabled) => {
                this.settings.set_boolean(key, enabled);
                if (enabled)
                    this.recovery.scheduleAll();
                else
                    this.recovery.cancel();
            });
            menu.addMenuItem(toggle);
        }
        addWindowActions(menu, outputs);
        addMoves(menu, outputs, this.recovery);
        if (remote.length) {
            let canMove = false;
            try {
                plan(state, target, 'right');
                canMove = true;
            } catch {
                note(menu, _('Disposition complexe ou miroir. Utilisez les réglages GNOME.'));
            }
            if (canMove && !this.trial) {
                note(menu, _('Placer l’écran virtuel') + ' · ' + target, 'dd-heading');
                for (const [side, label] of [['left', _('←  À gauche')], ['right', _('→  À droite')],
                    ['top', _('↑  Au-dessus')], ['bottom', _('↓  En dessous')]]) {
                    menu.addMenuItem(new this.Action(label, () => this.apply(state, target, side)));
                }
            }
        } else {
            note(menu, _('Étendre ce bureau sur un autre ordinateur'), 'dd-heading');
            if (this.rdp) {
                const extend = this.rdp.get_string('screen-share-mode') === 'extend';
                const enabled = this.rdp.get_boolean('enable');
                note(menu, (extend ? _('Mode étendu') : _('Mode miroir')) + ' · ' +
                    (enabled ? _('Partage activé') : _('Partage désactivé')));
                if (!extend) {
                    menu.addMenuItem(new this.Action(_('Utiliser un écran supplémentaire'), () => {
                        if (!this.rdp.set_string('screen-share-mode', 'extend'))
                            Main.notify(_('Écrans'), _('Action indisponible sur ce poste'));
                    }));
                }
            }
            menu.addAction(_('Configurer le partage du bureau…'), () =>
                this.open('gnome-control-center', 'system', 'remote-desktop'));
            const hint = note(menu, _('Sur l’autre ordinateur, connectez Remmina à ce poste en RDP plein écran.'));
            if (this.item.menu.isOpen)
                this.showAddress(hint);
        }
        if (this.settings && !this.trial)
            this.memoryActions(menu, state);
        menu.addAction(_('Positionner les écrans…'), () => this.open('gnome-control-center', 'display'));
        menu.addAction(_('Utiliser cet écran pour un autre PC · Remmina'), () => this.open('remmina'));
    }

    async beginTrial(snapshot, call = request) {
        if (this.busy || this.trial || this.token.is_cancelled())
            return;
        this.busy = true;
        this.cancelObservation();
        // A Shell disable must not cancel a submitted write before we can undo it.
        const token = new Gio.Cancellable();
        try {
            const state = await call('GetCurrentState', null, token);
            const trial = panelTrial(state);
            if (!trial || state[0] !== snapshot[0] || this.token.is_cancelled())
                throw new Error('STALE');
            let deadline;
            await applyRows(state, trial.temporary, token, call, true, () => !this.token.is_cancelled(), () => {
                this.trial = trial;
                deadline = GLib.get_monotonic_time() + 120000000;
            });
            const remaining = Math.floor((deadline - GLib.get_monotonic_time()) / 1000);
            if (this.token.is_cancelled() || remaining <= 0)
                return;
            this.trialTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, remaining, () => {
                this.trialTimer = 0;
                this.endTrial(call);
                return GLib.SOURCE_REMOVE;
            });
            Main.notify(_('Écrans'), _('Écran interne désactivé pour 2 minutes.'));
        } catch {
            if (!this.token.is_cancelled())
                Main.notify(_('Écrans'), _('Placement indisponible. Ouvrez les réglages Écrans de GNOME.'));
        } finally {
            this.busy = false;
            if (this.trial && !this.trialTimer)
                await this.endTrial(call);
            else if (!this.token.is_cancelled()) {
                this.observe();
                this.refresh();
            }
        }
    }

    holdForGame(win, call = request) {
        if (this.busy || !this.trial || !this.trialTimer || this.token.is_cancelled())
            return false;
        const id = win.connect('unmanaged', () => this.endTrial(call));
        this.gameHold = {win, id};
        GLib.Source.remove(this.trialTimer);
        this.trialTimer = 0;
        return true;
    }

    async endTrial(call = request) {
        if (this.busy || !this.trial)
            return;
        this.busy = true;
        if (this.gameHold) {
            this.gameHold.win.disconnect(this.gameHold.id);
            this.gameHold = null;
        }
        if (this.trialTimer)
            GLib.Source.remove(this.trialTimer);
        this.trialTimer = 0;
        const token = new Gio.Cancellable();
        let restored = false;
        try {
            const live = await call('GetCurrentState', null, token);
            if (!this.trial.matches(live)) {
                this.trial = null;
                this.signature = virtualConnectors(live);
                throw new Error('STALE');
            }
            await applyRows(live, this.trial.original, token, call, true, () => true);
            restored = true;
            this.trial = null;
        } catch {
            // Never learn the temporary layout. Allow retry after a transient
            // failure, but never overwrite a separately edited configuration.
            if (!this.token.is_cancelled())
                Main.notify(_('Écrans'), _('Disposition modifiée. Vérifiez les écrans dans les réglages GNOME.'));
        } finally {
            this.busy = false;
            if (!this.token.is_cancelled()) {
                if (restored)
                    this.observe();
                this.refresh();
            }
        }
    }

    async apply(state, target, side) {
        if (this.busy || this.trial || this.token.is_cancelled())
            return;
        this.cancelObservation();
        this.manual = true;
        this.busy = true;
        try {
            await place(state, target, side, this.token);
            if (!this.token.is_cancelled())
                Main.notify(_('Écrans'), _('Vérifiez la disposition et confirmez dans GNOME.'));
        } catch (error) {
            if (!this.token.is_cancelled())
                Main.notify(_('Écrans'), error.message === 'STALE' ? _('Les écrans ont changé. Réessayez.') :
                    _('Placement indisponible. Ouvrez les réglages Écrans de GNOME.'));
        } finally {
            this.busy = false;
            this.observe();
            if (!this.token.is_cancelled())
                this.refresh();
        }
    }

    destroy() {
        this.retired.destroy();
        this.virtualPanel.destroy();
        this.chatWindowScale.destroy();
        this.recovery.clear();
        this.cancelObservation();
        this.memorySignals.forEach(id => this.settings.disconnect(id));
        this.token.cancel();
        this.endTrial();
        Main.layoutManager.disconnect(this.monitor);
        if (this.changed)
            this.rdp.disconnect(this.changed);
    }
}
