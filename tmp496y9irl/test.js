import {remember, restore} from 'file:///home/gumiow/Documents/ecotonomica-main/workspace/.worktrees/gdm_replica/worker_frontend/extension/layoutMemory.js';
import {plan} from 'file:///home/gumiow/Documents/ecotonomica-main/workspace/.worktrees/gdm_replica/worker_frontend/extension/placement.js';

import GLib from 'gi://GLib';
function check(ok, detail) { if (!ok) throw new Error(detail); }
const names = ['eDP-1', 'HDMI-1', 'Meta-1'];
const sizes = [[1920,1080], [1280,720], [800,600]];
const specs = names.map(name => [name, 'Vendor', 'Product', name]);
const monitors = specs.map((spec, i) => [spec, [
    [names[i] + '-old', 640, 480, 60, 1, [1], {}],
    [names[i] + '-current', ...sizes[i], 60, 1, [1,2], {'is-current': new GLib.Variant('b', true)}]
], {}]);
const logical = [[0,0,2,0,true,[specs[0]],{}], [960,120,1,1,false,[specs[1]],{}],
    [1680,120,1,0,false,[specs[2]],{}]];
function state() {
    return new GLib.Variant('(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})',
        [12, monitors, logical, {'layout-mode': new GLib.Variant('u', 1)}]).deepUnpack();
}
function apply(input, side) {
    const output = plan(input, 'Meta-1', side);
    return new GLib.Variant('a(iiduba(ssa{sv}))', output).deepUnpack();
}
export function layout([, monitors, logical, properties]) {
    const physical = properties['layout-mode']?.unpack() === 2;
    return logical.flatMap(([x, y, scale, rotation, primary, outputs]) => {
        const names = outputs.map(([name]) => name);
        const modes = monitors.find(([[name]]) => name === names[0])?.[1];
        const mode = modes?.find(row => row[6]['is-current']?.unpack());
        if (!mode || !scale)
            return [];
        const [, w, h] = mode;
        const divisor = physical ? 1 : scale;
        return [{x, y, primary, names, virtual: names.some(name => /^Meta-\d+$/.test(name)),
            width: Math.round((rotation % 2 ? h : w) / divisor),
            height: Math.round((rotation % 2 ? w : h) / divisor)}];
    });
}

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

async function applyRows(state, rows, token, call, temporary, valid) {
    // Keep the current monitor-specific choices when Mutter exposes them.
    for (const row of rows) {
        const [name, , opts] = row[5][0];
        const physical = state[1].find(([[id]]) => id === name)[2];
        for (const key of ['color-mode', 'underscanning']) {
            if (physical[key])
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

function addMoves(menu, outputs) {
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
        }, 'window-new-symbolic');
    }
}

export class Screens {
    constructor(menu, Section, Action, settings) {
        this.settings = settings;
        this.Action = Action;
        this.item = new PopupMenu.PopupSubMenuMenuItem(_('Écrans'), true);
        this.item.icon.icon_name = 'video-display-symbolic';
        menu.addMenuItem(this.item);
        this.body = new Section(0.43);
        this.item.menu.addMenuItem(this.body);
        this.token = new Gio.Cancellable();
        const schema = Gio.SettingsSchemaSource.get_default()?.lookup('org.gnome.desktop.remote-desktop.rdp', true);
        if (schema?.has_key('enable') && schema.has_key('screen-share-mode')) {
            this.rdp = new Gio.Settings({settings_schema: schema});
            this.changed = this.rdp.connect('changed', () => this.refresh());
        }
        this.monitor = Main.layoutManager.connect('monitors-changed', () => {
            this.observe();
            this.refresh();
        });
        this.memorySignals = ['remember-layout', 'saved-layout'].map(key =>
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
        if (this.token.is_cancelled() || !this.settings.get_boolean('remember-layout'))
            return;
        const observation = this.observation = {};
        const saved = this.settings.get_string('saved-layout');
        const valid = () => this.observation === observation && !this.token.is_cancelled() &&
            !this.busy && this.settings.get_boolean('remember-layout') &&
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

    memoryActions(menu, state) {
        const settings = this.settings;
        const enabled = settings.get_boolean('remember-layout');
        menu.addAction(enabled ? _('Désactiver la mémorisation') : _('Mémoriser la disposition'),
            () => settings.set_boolean('remember-layout', !enabled));
        if (settings.get_string('saved-layout')) {
            menu.addAction(_('Oublier la disposition'), () => {
                settings.set_boolean('remember-layout', false);
                settings.set_string('saved-layout', '');
            });
        }
        if (state && enabled) {
            menu.addAction(_('Retenir cette disposition'), async () => {
                const observation = this.observation;
                try {
                    const live = await request('GetCurrentState', null, this.token);
                    if (!this.token.is_cancelled() && this.observation === observation &&
                        !this.busy && settings.get_boolean('remember-layout') && state[0] === live[0] &&
                        settings.set_string('saved-layout', remember(live)))
                        return;
                } catch {
                    // The menu may have outlived this configuration.
                }
                if (!this.token.is_cancelled())
                    Main.notify(_('Écrans'), _('Les écrans ont changé. Réessayez.'));
            });
        }
    }

    async refresh() {
        const seq = this.seq = {};
        let state;
        try {
            state = await request('GetCurrentState', null, this.token);
        } catch {
            state = null;
        }
        if (this.token.is_cancelled() || this.seq !== seq)
            return;
        // A Shell reload is not a new attachment. Track short disconnects too.
        if (state) {
            const current = virtualConnectors(state);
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
        this.virtual = remote.length > 0;
        this.onChange?.();
        const title = outputs.length ? _('Écrans') + ' · ' + outputs.length : _('Écrans');
        this.item.label.text = remote.some(o => o.names.length === 1) && outputs.length > 1
            ? title + ' · ' + _('Étendu') : title;
        menu.removeAll();
        if (outputs.length)
            diagram(menu, outputs);
        else
            note(menu, _('Disposition indisponible'));
        addWindowActions(menu, outputs);
        addMoves(menu, outputs);
        if (remote.length) {
            let canMove = false;
            try {
                plan(state, target, 'right');
                canMove = true;
            } catch {
                note(menu, _('Disposition complexe ou miroir. Utilisez les réglages GNOME.'));
            }
            if (canMove) {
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
        if (this.settings)
            this.memoryActions(menu, state);
        menu.addAction(_('Positionner les écrans…'), () => this.open('gnome-control-center', 'display'));
        menu.addAction(_('Utiliser cet écran pour un autre PC · Remmina'), () => this.open('remmina'));
    }

    async apply(state, target, side) {
        if (this.busy || this.token.is_cancelled())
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
        this.cancelObservation();
        this.memorySignals.forEach(id => this.settings.disconnect(id));
        this.token.cancel();
        Main.layoutManager.disconnect(this.monitor);
        if (this.changed)
            this.rdp.disconnect(this.changed);
    }
}
const _ = text => text;
class Widget {
    constructor(props) {
        this.label = {text:props, clutter_text:{}, add_style_class_name(){}};
    }
    set_size() {}
    set_position() {}
    add_child() {}
}
const St = {ThemeContext: {get_for_stage:()=>({scale_factor:2})}, Widget, Bin:Widget, Label:Widget};
const global = {stage:{},display:{get_focus_window:()=>null}};
const Clutter = {ActorAlign:{CENTER:1}};
const PopupMenu = {PopupBaseMenuItem:Widget, PopupMenuItem:Widget};
const menu = Object.create(Screens.prototype);
const rows = [];
menu.item = {menu:{isOpen:false},label:{}};
menu.body = {removeAll:()=>rows.splice(0),addMenuItem:i=>rows.push(i),
    addAction:text=>rows.push(new Widget(text))};
menu.Action = class extends Widget {};
menu.rdp = {get_string:()=> 'mirror-primary', get_boolean:()=>false};
const has = text=>rows.some(r=>r.label.text?.includes?.(text));
const input = state();
menu.draw(input);
check(has('À droite') && has('Au-dessus') && menu.item.label.text.includes('3'), 'connected');
input[2].pop();
menu.draw(input);
check(!has('À droite') && has('Partage désactivé') && has('Utiliser un écran'), 'disconnected');
menu.draw(null);
check(has('Disposition indisponible') && has('Positionner les écrans'), 'native fallback');
