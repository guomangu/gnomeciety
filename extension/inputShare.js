import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

// Shell owns the lifetime pipe. Only fixed status messages come back over it.
export class InputShare {
    constructor(menu, panel, matchesGame) {
        this.matchesGame = matchesGame;
        this.icon = new St.Icon({icon_name: 'input-keyboard-symbolic',
            style_class: 'system-status-icon', visible: false});
        panel.add_child(this.icon);
        this.stopRow = new PopupMenu.PopupMenuItem(_('Arrêter le partage'));
        this.stopRow.visible = false;
        this.stopRow.connect('activate', () => this.stop());
        menu.addMenuItem(this.stopRow);
        const receive = new PopupMenu.PopupSubMenuMenuItem(_('Recevoir clavier et souris'), true);
        receive.icon.icon_name = 'input-keyboard-symbolic';
        menu.addMenuItem(receive);
        receive.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this.load(receive.menu);
        });
    }

    note(menu, text) {
        menu.addMenuItem(new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false}));
    }

    load(menu) {
        this.query?.cancel();
        const token = this.query = new Gio.Cancellable();
        menu.removeAll();
        if (this.session)
            return this.note(menu, _('Un partage est déjà en cours'));
        const failure = () => this.note(menu, _('Vérifier le compagnon et les clés de contrôle'));
        try {
            const flags = Gio.SubprocessFlags;
            const proc = Gio.Subprocess.new(['distributed-desktops', 'input-peers'],
                flags.STDOUT_PIPE | flags.STDERR_SILENCE);
            proc.communicate_utf8_async(null, token, (child, result) => {
                if (token.is_cancelled())
                    return;
                try {
                    const [, out] = child.communicate_utf8_finish(result);
                    const peers = out.split('\n').filter(id => /^[a-zA-Z0-9_-]{1,48}$/.test(id));
                    if (!child.get_successful() || !peers.length)
                        return failure();
                    this.note(menu, _('Contrôle de toute la session · invitation de 90 s'));
                    for (const id of peers)
                        menu.addAction(_('Autoriser une fois') + ' · ' + id, () => this.start(id, 'receive'));
                } catch {
                    failure();
                }
            });
        } catch {
            failure();
        }
    }

    addHost(menu, id) {
        const send = new PopupMenu.PopupSubMenuMenuItem(_('Partager clavier et souris'), true);
        send.icon.icon_name = 'input-keyboard-symbolic';
        menu.addMenuItem(send);
        this.note(send.menu, _('Autoriser d’abord sur le poste distant'));
        this.note(send.menu, _('Retour · Ctrl + Alt + Maj + Super gauches'));
        for (const [side, title] of [['left', _('Bord gauche')], ['right', _('Bord droit')],
            ['top', _('Bord supérieur')], ['bottom', _('Bord inférieur')]])
            send.menu.addAction(title, () => this.start(id, side));
    }

    blocked() {
        const win = global.display.get_focus_window();
        return Main.sessionMode.currentMode !== 'user' || Main.overview.visible ||
            (win && (this.matchesGame(win) || [win.get_wm_class(), win.get_gtk_application_id()]
                .some(value => /remmina|kwin_wayland/i.test(value ?? ''))));
    }

    start(id, side) {
        const title = _('Clavier et souris');
        if (this.session)
            return Main.notify(title, _('Un partage est déjà en cours'));
        if (this.blocked())
            return Main.notify(title, _('Quitter le jeu ou le bureau distant avant le partage'));
        const state = this.session = {signals: [], id, side};
        const listen = (obj, signal, cb) => state.signals.push([obj, obj.connect(signal, cb)]);
        const guard = () => {
            if (this.blocked())
                this.stop(_('Partage interrompu'));
        };
        try {
            listen(Main.sessionMode, 'updated', guard);
            listen(global.display, 'notify::focus-window', guard);
            listen(Main.layoutManager, 'monitors-changed', () => this.stop(_('Écrans modifiés')));
            listen(Main.overview, 'showing', () => this.stop(_('Partage interrompu')));
            const flags = Gio.SubprocessFlags;
            state.proc = Gio.Subprocess.new(['distributed-desktops', 'input-share', id, side],
                flags.STDIN_PIPE | flags.STDOUT_PIPE | flags.STDERR_SILENCE);
            state.pipe = state.proc.get_stdin_pipe();
            state.reader = new Gio.DataInputStream({base_stream: state.proc.get_stdout_pipe()});
            state.token = new Gio.Cancellable();
            this.update(state, _('Préparation'));
            this.read(state);
        } catch {
            this.stop(_('Vérifier le compagnon et les clés de contrôle'));
        }
    }

    update(state, message) {
        const direction = state.side === 'receive' ? ' ← ' : ' → ';
        this.icon.visible = true;
        this.icon.accessible_name = message + direction + state.id;
        this.stopRow.visible = true;
        this.stopRow.label.text = _('Arrêter le partage') + ' · ' + message + direction + state.id;
    }

    read(state) {
        state.reader.read_line_async(GLib.PRIORITY_DEFAULT, state.token, (stream, result) => {
            if (this.session !== state)
                return;
            try {
                const [line] = stream.read_line_finish_utf8(result);
                if (line === 'MISSING' || line === 'VERSION')
                    return this.stop(_('Lan Mouse 0.12.0 et Bubblewrap requis'));
                if (line === null)
                    return this.stop(state.ready ? _('Liaison interrompue') :
                        _('Vérifier l’invitation, les portails GNOME et la liaison SSH'));
                const text = {WAITING: _('En attente · 90 s'), PORTAL: _('Autorisation GNOME'),
                    ARMED: _('Partage prêt'), ENTERED: _('Partage prêt')}[line];
                if (!text)
                    return this.stop(_('Partage interrompu'));
                if (line === 'ARMED') {
                    state.ready = true;
                    Main.notify(_('Clavier et souris'), state.id + ' · ' +
                        (state.side === 'receive' ? _('Partage prêt') :
                            _('Retour · Ctrl + Alt + Maj + Super gauches')));
                }
                this.update(state, text);
                this.read(state);
            } catch {
                this.stop(_('Partage interrompu'));
            }
        });
    }

    stop(reason = null) {
        const state = this.session;
        if (!state)
            return;
        this.session = null;
        state.token?.cancel();
        try {
            state.pipe?.close(null);
        } catch {
            state.proc?.force_exit();
        }
        for (const [obj, signal] of state.signals)
            obj.disconnect(signal);
        this.icon.visible = this.stopRow.visible = false;
        if (reason && Main.sessionMode.currentMode === 'user')
            Main.notify(_('Clavier et souris'), reason);
    }

    destroy() {
        this.query?.cancel();
        this.stop();
    }
}
