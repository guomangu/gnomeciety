import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import {plan} from './placement.js';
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
    // Mutter checks the serial again on each call. No fallback to temporary changes.
    for (const method of [0, 2]) {
        if (token.is_cancelled())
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
    constructor(menu, Section, Action) {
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
        this.monitor = Main.layoutManager.connect('monitors-changed', () => this.refresh());
        this.item.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this.refresh();
        });
        this.refresh();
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
        menu.addAction(_('Positionner les écrans…'), () => this.open('gnome-control-center', 'display'));
        menu.addAction(_('Utiliser cet écran pour un autre PC · Remmina'), () => this.open('remmina'));
    }

    async apply(state, target, side) {
        if (this.busy || this.token.is_cancelled())
            return;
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
            if (!this.token.is_cancelled())
                this.refresh();
        }
    }

    destroy() {
        this.token.cancel();
        Main.layoutManager.disconnect(this.monitor);
        if (this.changed)
            this.rdp.disconnect(this.changed);
    }
}
