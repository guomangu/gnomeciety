import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ControlsState} from 'resource:///org/gnome/shell/ui/overviewControls.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export class Activities {
    constructor(shell, clean) {
        this.shell = shell;
        this.clean = clean;
        this.scroll = new St.ScrollView({visible: false, style_class: 'dd-activities'});
        this.scroll.set_policy(St.PolicyType.NEVER, St.PolicyType.AUTOMATIC);
        this.list = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL});
        this.scroll.set_child(this.list);
        Main.layoutManager.overviewGroup.add_child(this.scroll);
        // overviewGroup also contains the app grid. A ScrollView above it can
        // consume page scrolls even if all its cards are read-only.
        const controls = Main.overview._overview?.controls ?? Main.overview.controls;
        this.adjustment = controls?._stateAdjustment;
        this.apps = controls?.dash?.showAppsButton;
        this.search = controls?.searchController ?? controls?._searchController;
        this.grid = controls?.appDisplay;
        this.signals = [];
        const listen = (obj, signal, callback) => {
            if (obj?.connect)
                this.signals.push([obj, obj.connect(signal, callback)]);
        };
        const sync = () => {
            if (!this.inPicker())
                this.scroll.hide();
            else if (!this.scroll.visible)
                this.draw();
        };
        listen(this.adjustment, 'notify::value', sync);
        listen(this.adjustment, 'notify::gesture-in-progress', sync);
        listen(this.apps, 'notify::checked', sync);
        listen(this.search, 'notify::search-active', sync);
        listen(this.grid, 'notify::visible', sync);
        listen(this.grid, 'notify::opacity', sync);
        listen(Main.overview, 'shown', sync);
        listen(Main.overview, 'hiding', () => {
            this.closing = true;
            this.scroll.hide();
        });
        listen(Main.overview, 'showing', () => {
            this.closing = false;
            this.draw();
            shell.refresh(true);
            shell.pollImports();
        });
        listen(Main.layoutManager, 'monitors-changed', () => this.draw());
        listen(Main.overview, 'hidden', () => {
            this.scroll.hide();
            if (!shell.button.menu.isOpen)
                shell.endPoll();
            if (!this.pending || this.idle)
                return;
            this.idle = GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                this.idle = 0;
                const pending = this.pending;
                this.pending = null;
                if (pending &&
                    shell.auto.entries.get(pending[0])?.data?.session === pending[1]) {
                    shell.reveal = pending;
                    shell.button.menu.open();
                }
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    inPicker() {
        if (!Main.overview.visible || Main.overview.animationInProgress || this.closing ||
            this.apps?.checked || this.search?.searchActive || this.adjustment?.gestureInProgress ||
            this.adjustment?.value !== ControlsState.WINDOW_PICKER)
            return false;
        // V-Shell may switch the dash toggle only at the end of an animation.
        const transition = this.adjustment.getStateTransitionParams?.();
        if (transition && transition.finalState !== ControlsState.WINDOW_PICKER)
            return false;
        return !this.grid?.visible || this.grid.opacity === 0;
    }

    draw() {
        const monitor = Main.layoutManager.primaryMonitor;
        const {auto} = this.shell;
        this.list.destroy_all_children();
        this.scroll.hide();
        if (!monitor || !this.inPicker())
            return;
        let rows = 0;
        for (const entry of auto.entries.values()) {
            const name = this.clean(entry.name);
            if (!entry.data) {
                const message = entry.loading ? _('Connexion…') : this.shell.accessMessage(entry.error);
                const row = new St.Label({style_class: 'dd-host', text: name + '\n' + message});
                row.clutter_text.line_wrap = true;
                row.clutter_text.ellipsize = 0;
                this.list.add_child(row);
                rows++;
                continue;
            }
            const {session, cards} = entry.data;
            this.list.add_child(new St.Label({style_class: 'dd-host',
                text: name + (entry.activate ? '' : ' · ' + _('Lecture seule'))}));
            rows++;
            for (const [key, text, active, count] of cards) {
                const enabled = entry.activate && !active;
                const label = (active ? '● ' : '') + this.clean(text) + '\n' +
                    count + ' ' + _('fenêtre(s) propre(s) au bureau') + (active ? ' · ' + _('actif') : '');
                const card = new St.Button({label, accessible_name: name + ' ' + label,
                    reactive: enabled, can_focus: enabled, track_hover: enabled,
                    style_class: active ? 'dd-card dd-active' : 'dd-card'});
                if (enabled) {
                    card.connect('clicked', () => {
                        if (!this.inPicker())
                            return;
                        this.pending = [entry.id, session, key];
                        Main.overview.hide();
                    });
                }
                this.list.add_child(card);
                rows++;
            }
        }
        if (!rows)
            return;
        const s = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        const width = Math.min(205 * s, Math.floor(monitor.width / 4));
        this.scroll.set_position(monitor.x + monitor.width - width - 12 * s,
            monitor.y + Math.round(monitor.height * 0.26));
        this.scroll.set_size(width, Math.min(rows * 72 * s, Math.floor(monitor.height * 0.52)));
        this.scroll.show();
    }

    clear() {
        this.pending = null;
        this.scroll.hide();
        this.list.destroy_all_children();
    }

    destroy() {
        if (this.idle)
            GLib.Source.remove(this.idle);
        for (const [obj, signal] of this.signals.splice(0))
            obj.disconnect(signal);
        this.scroll.destroy();
    }
}
