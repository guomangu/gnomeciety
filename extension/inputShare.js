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

    options(options, settings, resume, NavigationItem) {
        this.settings = settings;
        const section = new PopupMenu.PopupMenuSection();
        let expanded = false;
        options.addMenuItem(new NavigationItem(_('Clavier et souris au démarrage'), () => {
            expanded = !expanded;
            if (expanded)
                this.drawProfiles(section);
            else
                section.removeAll();
        }));
        options.addMenuItem(section);
        options.connect('open-state-changed', (_menu, open) => {
            if (open && expanded)
                this.drawProfiles(section);
        });
        const selected = this.selected();
        if (resume && selected) {
            this.startup = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1500, () => {
                this.startup = 0;
                if (this.selected()?.[2] !== selected[2] || this.session ||
                    Main.sessionMode.currentMode !== 'user' || Main.sessionMode.isLocked)
                    return GLib.SOURCE_REMOVE;
                // GNOME can start directly in Activities. Leave it visible and
                // permit this initial overview only, never the lock screen.
                this.start(...selected, true);
                return GLib.SOURCE_REMOVE;
            });
        }
    }

    cancelStartup() {
        if (this.startup)
            GLib.Source.remove(this.startup);
        this.startup = 0;
    }

    profiles() {
        return this.settings.get_value('input-presets').deepUnpack().filter(([id, side, pin]) =>
            /^[a-zA-Z0-9_][a-zA-Z0-9_.:-]{0,127}$/.test(id) &&
            ['left', 'right', 'top', 'bottom', 'receive'].includes(side) &&
            /^[a-f0-9]{64}$/.test(pin));
    }

    selected() {
        const key = this.settings.get_string('input-startup');
        return key ? this.profiles().find(row => row[2] === key) : null;
    }

    save(rows) {
        if (!this.settings.set_value('input-presets', new GLib.Variant('a(sss)', rows))) {
            Main.notify(_('Clavier et souris'), _('Enregistrement impossible'));
            return false;
        }
        return true;
    }

    select(pin) {
        if (pin && !this.profiles().some(row => row[2] === pin))
            return;
        if (!this.settings.set_string('input-startup', pin)) {
            Main.notify(_('Clavier et souris'), _('Enregistrement impossible'));
            return;
        }
        this.cancelStartup();
        if (this.session?.automatic && this.session.pin !== pin)
            this.stop();
        Main.notify(_('Clavier et souris'), pin ? _('Démarrage automatique activé') :
            _('Démarrage automatique désactivé'));
    }

    drawProfiles(menu) {
        menu.removeAll();
        const state = this.session;
        const current = this.selected();
        const names = {receive: _('Réception'), left: _('Bord gauche'), right: _('Bord droit'),
            top: _('Bord supérieur'), bottom: _('Bord inférieur')};
        const title = (id, side) => id + ' · ' + names[side];
        this.note(menu, current ? _('Au démarrage') + ' · ' + title(...current) :
            _('Démarrage automatique désactivé'));
        if (this.settings.get_string('input-startup'))
            menu.addAction(_('Désactiver le démarrage automatique'), () => this.select(''));
        if (state?.ready && state.pin) {
            const {id, side, pin} = state;
            menu.addAction(_('Enregistrer le partage en cours') + ' · ' + title(id, side), () => {
                if (state !== this.session)
                    return;
                const rows = this.profiles().filter(row => row[0] !== id || row[1] !== side);
                if (this.save([...rows, [id, side, pin]]))
                    Main.notify(_('Clavier et souris'), _('Configuration enregistrée'));
            });
        } else {
            this.note(menu, state?.ready ? _('Vérifier la clé SSH pour enregistrer') :
                _('Établir un partage pour l’enregistrer'));
        }
        for (const [id, side, pin] of this.profiles()) {
            this.note(menu, title(id, side));
            menu.addAction(_('Relancer maintenant'), () => {
                if (this.profiles().some(row => row[2] === pin))
                    this.start(id, side, pin);
            });
            if (current?.[2] !== pin) {
                if (side === 'receive')
                    this.note(menu, _('Ce poste pourra contrôler toute votre session'));
                menu.addAction(side === 'receive' ? _('Autoriser ce poste à chaque démarrage') :
                    _('Utiliser à chaque démarrage'), () => this.select(pin));
            }
            menu.addAction(_('Oublier cette configuration'), () => {
                if (this.selected()?.[2] === pin)
                    this.select('');
                if (this.session?.pin === pin)
                    this.stop();
                if (this.save(this.profiles().filter(row => row[2] !== pin)) && side === 'receive') {
                    try {
                        const child = Gio.Subprocess.new(['distributed-desktops', 'input-forget', pin],
                            Gio.SubprocessFlags.STDERR_SILENCE);
                        child.wait_check_async(null, (proc, result) => {
                            try {
                                proc.wait_check_finish(result);
                            } catch {
                                Main.notify(_('Clavier et souris'), _('Cache du portail non effacé'));
                            }
                        });
                    } catch {
                        Main.notify(_('Clavier et souris'), _('Cache du portail non effacé'));
                    }
                }
            });
        }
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
        menu.addAction(_('Partager clavier et souris'), () => this.openLayout(id), 'input-keyboard-symbolic');
    }

    openLayout(id) {
        if (this.session)
            return Main.notify(_('Clavier et souris'), _('Un partage est déjà en cours'));
        if (this.layout)
            return Main.notify(_('Clavier et souris'), _('La fenêtre de placement est déjà ouverte'));
        const failure = () => Main.notify(_('Clavier et souris'),
            _('Placement indisponible. Vérifiez la version du compagnon local.'));
        try {
            const selected = this.selected();
            const side = selected?.[0] === id ? selected[1] : 'right';
            const flags = Gio.SubprocessFlags;
            const proc = Gio.Subprocess.new(['distributed-desktops', 'input-layout', id, side],
                flags.STDOUT_PIPE | flags.STDERR_SILENCE);
            this.layout = proc;
            proc.communicate_utf8_async(null, null, (child, result) => {
                if (this.layout !== child)
                    return;
                this.layout = null;
                try {
                    const [, text] = child.communicate_utf8_finish(result);
                    const choice = text.trim();
                    if (!child.get_successful())
                        return failure();
                    if (!choice)
                        return;
                    if (!['left', 'right', 'top', 'bottom'].includes(choice))
                        return failure();
                    this.start(id, choice);
                } catch {
                    failure();
                }
            });
        } catch {
            this.layout = null;
            failure();
        }
    }

    blocked(initialOverview = false) {
        const win = global.display.get_focus_window();
        return Main.sessionMode.currentMode !== 'user' || Main.sessionMode.isLocked ||
            (!initialOverview && Main.overview.visible) ||
            (win && (this.matchesGame(win) || [win.get_wm_class(), win.get_gtk_application_id()]
                .some(value => /remmina|kwin_wayland/i.test(value ?? ''))));
    }

    start(id, side, pin = null, automatic = false) {
        this.cancelStartup();
        const title = _('Clavier et souris');
        if (this.session)
            return Main.notify(title, _('Un partage est déjà en cours'));
        let initialOverview = automatic && Main.overview.visible;
        if (this.blocked(initialOverview))
            return Main.notify(title, _('Quitter le jeu ou le bureau distant avant le partage'));
        const state = this.session = {signals: [], id, side, pin, automatic};
        const listen = (obj, signal, cb) => state.signals.push([obj, obj.connect(signal, cb)]);
        const guard = () => {
            if (this.blocked(initialOverview))
                this.stop(_('Partage interrompu'));
        };
        try {
            listen(Main.sessionMode, 'updated', guard);
            listen(global.display, 'notify::focus-window', guard);
            listen(Main.layoutManager, 'monitors-changed', () => this.stop(_('Écrans modifiés')));
            if (initialOverview)
                listen(Main.overview, 'hidden', () => {
                    initialOverview = false;
                    guard();
                });
            listen(Main.overview, 'showing', () => this.stop(_('Partage interrompu')));
            const flags = Gio.SubprocessFlags;
            const args = ['distributed-desktops', 'input-share', id, side];
            if (pin)
                args.push(automatic ? '--resume' : '--preset', pin);
            state.proc = Gio.Subprocess.new(args,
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
                if (line && /^PROFILE [a-f0-9]{64}$/.test(line)) {
                    if (state.pin && state.pin !== line.slice(8))
                        return this.stop(_('Identité du poste modifiée'));
                    state.pin = line.slice(8);
                    return this.read(state);
                }
                if (line === 'NOT_READY')
                    return this.stop(_('Sur le poste distant, ouvrez Recevoir clavier et souris et autorisez cet ordinateur.'));
                if (line === 'ROUTE_MISMATCH')
                    return this.stop(_('Vérifiez le câble et l’interface réseau du profil.'));
                if (['REFUSED', 'DENIED', 'REVOKED'].includes(line))
                    return this.stop(_('Vérifiez l’appairage et les autorisations du poste distant.'));
                if (line === 'STALE')
                    return this.stop(_('Identité du poste modifiée'));
                if (line === 'MISSING' || line === 'VERSION')
                    return this.stop(_('Lan Mouse 0.12.0 et Bubblewrap requis'));
                if (line === null)
                    return this.stop(state.ready ? _('Liaison interrompue') :
                        _('Vérifier l’invitation, les portails GNOME et la liaison SSH'));
                const text = {STANDBY: _('En attente du poste'), RETRY: _('Nouvel essai réseau'),
                    WAITING: _('En attente · 90 s'), PORTAL: _('Autorisation GNOME'),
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
        this.layout?.force_exit();
        this.layout = null;
        this.cancelStartup();
        this.query?.cancel();
        this.stop();
    }
}
