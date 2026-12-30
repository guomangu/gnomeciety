import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

// Shell owns the lifetime pipe. Only fixed status messages come back over it.
export class InputShare {
    constructor(menu, panel) {
        this.icon = new St.Icon({icon_name: 'input-keyboard-symbolic',
            style_class: 'system-status-icon', visible: false});
        panel.add_child(this.icon);
        this.stopRow = new PopupMenu.PopupMenuItem(_('Arrêter le partage'));
        this.stopRow.visible = false;
        this.stopRow.connect('activate', () => {
            if (this.session?.side === 'receive')
                this.cooldown = GLib.get_monotonic_time() + 30000000;
            this.cancelStartup();
            this.stop();
        });
        menu.addMenuItem(this.stopRow);
    }

    receive(id, pin) {
        // During login the bridge can be exported before Mutter answers.
        // Report a transient state, without granting or opening a portal.
        if (!this.destroyed && !this.session && !this.layout && !this.draining &&
            !this.transition && !this.waitDisplay && !this.virtual &&
            (this.virtual === null || this.settle) &&
            GLib.get_monotonic_time() >= (this.cooldown ?? 0)) {
            if (this.virtual === null)
                this.checkDisplays?.();
            return 'REMOTE_BRIDGE';
        }
        if (this.displayBlocked())
            return 'BUSY';
        if (this.session) {
            const same = this.session.side === 'receive' && this.session.id === id &&
                this.session.pin === pin && !this.session.connected;
            return same ? 'STARTING' : 'BUSY';
        }
        if (this.layout || this.blocked() || GLib.get_monotonic_time() < (this.cooldown ?? 0))
            return 'BUSY';
        this.start(id, 'receive', pin, false, true);
        if (!this.session)
            return 'BUSY';
        Main.notify(_('Clavier et souris'), _('Demande du poste associé') + ' · ' + id);
        return 'STARTING';
    }

    options(options, settings, resume, NavigationItem, pendingPin = null) {
        this.settings = settings;
        const section = new PopupMenu.PopupMenuSection();
        let expanded = false;
        this.refreshProfiles = () => {
            if (expanded)
                this.drawProfiles(section);
        };
        options.addMenuItem(new NavigationItem(_('Clavier et souris au démarrage'), () => {
            expanded = !expanded;
            if (expanded)
                this.refreshProfiles();
            else {
                this.cancelRecent();
                section.removeAll();
            }
        }));
        options.addMenuItem(section);
        options.connect('open-state-changed', (_menu, open) => {
            if (open)
                this.refreshProfiles();
            else
                this.cancelRecent();
        });
        const selected = this.selected();
        if (selected && (resume || selected[2] === pendingPin))
            this.schedule(selected);
    }

    schedule(selected, retry = 0) {
        this.cancelStartup();
        this.scheduledPin = selected[2];
        if (this.virtual)
            this.showSuspension(selected[0], true);
        else if (retry) {
            this.stopRow.label.text = _('Annuler la reprise du partage') + ' · ' + selected[0];
            this.stopRow.visible = true;
        }
        this.startup = GLib.timeout_add(GLib.PRIORITY_DEFAULT, retry || 1500, () => {
            const valid = this.sameProfile(selected) && !this.session;
            if (valid && this.blocked()) {
                if (this.virtual === null)
                    this.checkDisplays?.();
                return GLib.SOURCE_CONTINUE;
            }
            this.startup = 0;
            this.scheduledPin = null;
            if (!this.session && !this.resumeProfile)
                this.stopRow.visible = false;
            if (valid) {
                this.start(...selected, true);
                if (this.session)
                    this.session.retry = retry;
            }
            return GLib.SOURCE_REMOVE;
        });
    }

    // Only the selected profile may continue waiting through a local lock.
    // Never reopen a portal, an active share or a manually stopped session.
    pendingStartup() {
        const state = this.session;
        if (state?.pin && !state.connected && !state.ready &&
            !state.paired) {
            const selected = this.selected();
            if (selected?.[2] === state.pin && selected[0] === state.id && selected[1] === state.side)
                return state.pin;
        }
        if (this.resumeProfile && this.sameProfile(this.resumeProfile))
            return this.resumeProfile[2];
        return this.scheduledPin ?? null;
    }

    cancelStartup() {
        if (this.startup)
            GLib.Source.remove(this.startup);
        this.startup = 0;
        this.scheduledPin = null;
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
        this.cancelResume();
        if (this.session?.automatic && this.session.pin !== pin)
            this.stop();
        Main.notify(_('Clavier et souris'), pin ? _('Démarrage automatique activé') :
            _('Démarrage automatique désactivé'));
    }

    remember(id, side, pin, activate) {
        const rows = this.profiles().filter(row => row[0] !== id || row[1] !== side);
        const selected = this.selected();
        if (!this.save([...rows, [id, side, pin]]))
            return;
        if (activate)
            this.select(pin);
        else {
            if (selected && selected[0] === id && selected[1] === side && selected[2] !== pin)
                this.select('');
            Main.notify(_('Clavier et souris'), _('Configuration enregistrée'));
        }
    }

    cancelRecent() {
        this.lookup?.force_exit();
        this.lookup = null;
    }

    recent(menu, title) {
        const failure = () => this.note(menu, _('Impossible de rechercher les partages précédents.'));
        try {
            const flags = Gio.SubprocessFlags;
            const proc = this.lookup = Gio.Subprocess.new(['distributed-desktops', 'input-recent'],
                flags.STDOUT_PIPE | flags.STDERR_SILENCE);
            proc.communicate_utf8_async(null, null, (child, result) => {
                if (child !== this.lookup)
                    return;
                this.lookup = null;
                try {
                    const [, output] = child.communicate_utf8_finish(result);
                    if (!child.get_successful())
                        return failure();
                    const pins = new Set(this.profiles().map(row => row[2]));
                    const rows = JSON.parse(output);
                    for (const row of rows) {
                        if (!Array.isArray(row) || row.length !== 3)
                            continue;
                        const [id, side, pin] = row;
                        if (!/^[a-zA-Z0-9_][a-zA-Z0-9_.:-]{0,127}$/.test(id) ||
                            !['left', 'right', 'top', 'bottom'].includes(side) ||
                            !/^[a-f0-9]{64}$/.test(pin) || pins.has(pin))
                            continue;
                        pins.add(pin);
                        menu.addAction(_('Activer au démarrage') + ' · ' + title(id, side),
                            () => this.remember(id, side, pin, true));
                    }
                    if (!pins.size)
                        this.note(menu, _('Dans le plan de partage, cochez le lancement à l’ouverture de session.'));
                } catch {
                    failure();
                }
            });
        } catch {
            this.lookup = null;
            failure();
        }
    }

    sideName(side) {
        return {receive: _('Réception'), left: _('Bord gauche'), right: _('Bord droit'),
            top: _('Bord supérieur'), bottom: _('Bord inférieur')}[side];
    }

    drawProfiles(menu) {
        this.cancelRecent();
        menu.removeAll();
        const state = this.session;
        const current = this.selected();
        const title = (id, side) => id + ' · ' + this.sideName(side);
        if (this.virtual || this.transition || this.waitDisplay) {
            this.note(menu, _('Partage suspendu pendant l’extension d’écran.'));
            if (this.resumeProfile || this.scheduledPin)
                this.note(menu, _('Reprise après déconnexion de l’écran.'));
            else if (current)
                this.note(menu, _('Après déconnexion de l’écran, choisissez « Relancer maintenant ».'));
        }
        if (current)
            this.note(menu, _('Au démarrage') + ' · ' + title(...current));
        if (this.settings.get_string('input-startup'))
            menu.addAction(_('Désactiver le démarrage automatique'), () => this.select(''));
        if (state?.ready && state.pin) {
            const {id, side, pin} = state;
            if (!this.profiles().some(row => row[2] === pin)) {
                if (side === 'receive')
                    this.note(menu, _('Ce poste pourra contrôler toute votre session'));
                menu.addAction(_('Activer au démarrage') + ' · ' + title(id, side), () => {
                    if (state === this.session)
                        this.remember(id, side, pin, true);
                });
                menu.addAction(_('Enregistrer le partage en cours') + ' · ' + title(id, side), () => {
                    if (state === this.session)
                        this.remember(id, side, pin, false);
                });
            }
        } else if (state) {
            this.note(menu, state.ready ? _('Vérifier la clé SSH pour enregistrer') : _('Préparation'));
        } else {
            this.recent(menu, title);
        }
        for (const [id, side, pin] of this.profiles()) {
            this.note(menu, title(id, side));
            menu.addAction(_('Relancer maintenant'), () => {
                if (!this.savedProfile([id, side, pin]) || state !== this.session)
                    return;
                if (state?.ready && state.id === id && state.side === side &&
                    state.pin === pin && side !== 'receive')
                    this.restartSender(state);
                else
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
                if (this.save(this.profiles().filter(row => row[2] !== pin)))
                    this.clearCache(pin);
            });
        }
        if (!state)
            menu.addAction(_('Effacer les autorisations mémorisées'), () => {
                if (!this.session)
                    this.clearCache('all');
            });
    }

    clearCache(pin) {
        const failed = () => Main.notify(_('Clavier et souris'), _('Cache du portail non effacé'));
        try {
            const child = Gio.Subprocess.new(['distributed-desktops', 'input-forget', pin],
                Gio.SubprocessFlags.STDERR_SILENCE);
            child.wait_check_async(null, (proc, result) => {
                try {
                    proc.wait_check_finish(result);
                    if (pin === 'all')
                        Main.notify(_('Clavier et souris'), _('Autorisations locales effacées'));
                } catch {
                    failed();
                }
            });
        } catch {
            failed();
        }
    }

    note(menu, text) {
        menu.addMenuItem(new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false}));
    }

    addHost(menu, id) {
        menu.addAction(_('Partager clavier et souris'), () => this.openLayout(id), 'input-keyboard-symbolic');
    }

    openLayout(id) {
        if (this.displayBlocked())
            return Main.notify(_('Clavier et souris'), _('Partage suspendu pendant l’extension d’écran.'));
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
                    const match = /^(left|right|top|bottom)( startup)?$/.exec(text.trim());
                    if (!child.get_successful())
                        return failure();
                    if (!match)
                        return text.trim() ? failure() : undefined;
                    this.start(id, match[1], null, false, false, Boolean(match[2]));
                } catch {
                    failure();
                }
            });
        } catch {
            this.layout = null;
            failure();
        }
    }

    savedProfile([id, side, pin]) {
        return this.profiles().some(row => row[0] === id && row[1] === side && row[2] === pin);
    }

    // A manual retry is one fresh --preset attempt after the previous
    // supervisor exits, never an automatic request for a remote portal.
    restartSender(state) {
        if (this.blocked() || !state.proc?.wait_async)
            return;
        this.stop();
        this.restartProfile = [state.id, state.side, state.pin];
        this.stopRow.label.text = _('Annuler la reprise du partage') + ' · ' + state.id;
        this.stopRow.visible = true;
    }

    sameProfile(profile) {
        const current = this.selected();
        return current && profile.every((value, index) => value === current[index]);
    }

    displayBlocked() {
        return this.destroyed || this.virtual === null || this.virtual || this.transition ||
            this.waitDisplay || this.settle || this.draining;
    }

    blocked() {
        return this.displayBlocked() || Main.sessionMode.currentMode !== 'user' || Main.sessionMode.isLocked;
    }

    cancelResume() {
        this.resumeProfile = this.restartProfile = null;
        if (!this.session)
            this.stopRow.visible = false;
    }

    showSuspension(id, resume) {
        const message = _('Partage suspendu pendant l’extension d’écran.');
        if (resume) {
            this.stopRow.label.text = _('Reprise suspendue') + ' · ' + id + ' · ' +
                _('Annuler la reprise du partage');
            this.stopRow.visible = true;
        }
        const next = resume ? _('Reprise après déconnexion de l’écran.') :
            this.selected()?.[0] === id ? _('Après déconnexion de l’écran, choisissez « Relancer maintenant ».') : '';
        Main.notify(_('Clavier et souris'), id + ' · ' + message + (next ? ' ' + next : ''));
    }

    // Pause both directions, including paired reception. Never replay a peer
    // request, an unconfirmed portal, or a profile merely saved in the list.
    suspendInput() {
        if (this.restartProfile)
            this.cancelResume();
        this.layout?.force_exit();
        this.layout = null;
        const state = this.session;
        if (!state)
            return;
        const profile = [state.id, state.side, state.pin];
        const resume = !state.paired && state.pin && (state.ready || !state.connected) &&
            this.sameProfile(profile);
        this.stop();
        if (resume)
            this.resumeProfile = profile;
        this.showSuspension(state.id, resume);
    }

    // EOF initiates shutdown. Only wait_finish proves that the supervisor
    // exited. A timeout cancels this RDP attempt, never the underlying wait.
    async pauseForDisplay() {
        if (this.transition || this.virtual || this.virtual === null || this.waitDisplay ||
            this.destroyed || Main.sessionMode.currentMode !== 'user' || Main.sessionMode.isLocked)
            return false;
        this.transition = true;
        this.sawDisplay = false;
        this.cancelDisplayTimer('settle');
        this.suspendInput();
        if (this.draining) {
            const exited = await new Promise(resolve => {
                this.finishWait = resolve;
                this.exitTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 8000, () => {
                    this.exitTimer = 0;
                    this.finishWait = null;
                    resolve(false);
                    return GLib.SOURCE_REMOVE;
                });
            });
            if (!exited)
                return false;
        }
        return !this.destroyed && !this.virtual && this.virtual !== null &&
            Main.sessionMode.currentMode === 'user' && !Main.sessionMode.isLocked;
    }

    cancelDisplayTimer(key) {
        if (this[key])
            GLib.Source.remove(this[key]);
        this[key] = 0;
    }

    finishDisplay(state) {
        if (!this.transition || this.destroyed)
            return;
        this.transition = false;
        const delay = state === 'WAITING' ? 150000 : state === 'START_REQUESTED' ? 30000 : 0;
        if (!this.sawDisplay && delay) {
            this.waitDisplay = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
                this.waitDisplay = 0;
                this.resumeWhenStable();
                return GLib.SOURCE_REMOVE;
            });
        } else {
            this.resumeWhenStable();
        }
    }

    setVirtual(present) {
        if (this.destroyed || present === this.virtual)
            return;
        this.virtual = present;
        this.cancelDisplayTimer('settle');
        if (present) {
            const scheduled = this.scheduledPin && this.selected();
            if (scheduled && scheduled[2] === this.scheduledPin)
                this.showSuspension(scheduled[0], true);
            this.sawDisplay = true;
            this.cancelDisplayTimer('waitDisplay');
            this.suspendInput();
        } else if (present === false && (this.sawDisplay || this.resumeProfile || this.needsSettle)) {
            this.resumeWhenStable();
        }
        this.refreshProfiles?.();
    }

    resumeWhenStable() {
        this.needsSettle = true;
        if (this.displayBlocked())
            return;
        this.settle = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 2000, () => {
            this.settle = 0;
            this.needsSettle = this.sawDisplay = false;
            const profile = this.resumeProfile;
            const retry = this.restartProfile;
            this.cancelResume();
            if (!this.blocked() && !this.session) {
                if (retry && this.savedProfile(retry))
                    this.start(...retry);
                else if (profile && this.sameProfile(profile))
                    this.start(...profile, true);
            } else if (!this.destroyed && !this.session && profile && this.sameProfile(profile))
                this.schedule(profile);
            this.refreshProfiles?.();
            return GLib.SOURCE_REMOVE;
        });
    }

    start(id, side, pin = null, automatic = false, paired = false, saveStartup = false) {
        const title = _('Clavier et souris');
        if (this.session)
            return Main.notify(title, _('Un partage est déjà en cours'));
        if (this.displayBlocked())
            return Main.notify(title, _('Partage suspendu pendant l’extension d’écran.'));
        if (this.blocked())
            return Main.notify(title, _('Déverrouillez la session locale.'));
        this.cancelStartup();
        const state = this.session = {id, side, pin, automatic, paired, saveStartup, retry: 0, entered: false};
        try {
            state.signal = Main.sessionMode.connect('updated', () => {
                if (this.session === state && this.blocked()) {
                    const pending = this.pendingStartup();
                    this.stop();
                    if (pending)
                        this.schedule([state.id, state.side, pending]);
                }
            });
            const flags = Gio.SubprocessFlags;
            const args = ['distributed-desktops', 'input-share', id, side];
            if (pin)
                args.push(paired ? '--paired' : automatic ? '--resume' : '--preset', pin);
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
                if (line === 'NO_CACHE') {
                    Main.notify(_('Clavier et souris'), _('Cache privé indisponible. Autorisations temporaires.'));
                    return this.read(state);
                }
                if (line === 'RECONNECT') {
                    state.ready = state.entered = false;
                    state.connected = false;
                    this.refreshProfiles?.();
                }
                if (line === 'PORTAL')
                    state.connected = true;
                if (line === 'NOT_READY' || line === 'REMOTE_BRIDGE')
                    return this.stop(_('Vérifiez la version et l’activation de l’extension sur le poste distant.'));
                // Local seat contention precedes PORTAL. REMOTE_BUSY and
                // refusal remain final, even for a saved profile.
                if (line === 'BUSY' && state.automatic && !state.connected && !state.ready &&
                    state.side !== 'receive' && this.sameProfile([state.id, state.side, state.pin])) {
                    this.stop();
                    this.schedule([state.id, state.side, state.pin], Math.min(60000, state.retry * 2 || 2000));
                    return;
                }
                if (line === 'BUSY')
                    return this.stop(_('Écran déjà utilisé ou connexion en cours. Réessayez dans quelques secondes.'));
                if (line === 'REMOTE_BUSY')
                    return this.stop(_('Poste distant occupé. Vérifiez le partage en cours et réessayez.'));
                if (line === 'SESSION_LOCKED')
                    return this.stop(_('Déverrouillez la session du poste distant.'));
                if (line === 'DENIED')
                    return this.stop(_('Appairage complet requis. Vérifiez les clés de contrôle et Waypipe sur le poste distant.'));
                if (line === 'ROUTE_MISMATCH')
                    return this.stop(_('Vérifiez le câble et l’interface réseau du profil.'));
                if (['REFUSED', 'REVOKED'].includes(line))
                    return this.stop(_('Vérifiez l’appairage et les autorisations du poste distant.'));
                if (line === 'STALE')
                    return this.stop(_('Identité du poste modifiée'));
                if (line === 'MISSING' || line === 'VERSION')
                    return this.stop(_('Lan Mouse 0.12.0 et Bubblewrap requis'));
                if (line === null)
                    return this.stop(state.ready ? _('Liaison interrompue') :
                        _('Vérifier les portails GNOME et la liaison SSH'));
                if (line === 'ENTERED') {
                    if (!state.ready)
                        return this.stop(_('Partage interrompu'));
                    state.entered = true;
                }
                const armed = state.side === 'receive' ? _('En attente du pointeur') :
                    _('Tester le passage') + ' · ' + this.sideName(state.side);
                const text = {STANDBY: _('En attente du poste'), RETRY: _('En attente du réseau'),
                    RECONNECT: _('Reconnexion au poste…'),
                    WAIT_GNOME: _('En attente de GNOME'), WAIT_UNLOCK: _('En attente du déverrouillage'),
                    WAITING: _('En attente · 90 s'), PORTAL: _('Autorisation GNOME'),
                    ARMED: state.entered ? _('Passage détecté') : armed, ENTERED: _('Passage détecté')}[line];
                if (!text)
                    return this.stop(_('Partage interrompu'));
                if (line === 'ARMED' && !state.ready) {
                    state.ready = true;
                    if (state.saveStartup) {
                        state.saveStartup = false;
                        if (state.pin)
                            this.remember(state.id, state.side, state.pin, true);
                        else
                            Main.notify(_('Clavier et souris'), _('Vérifier la clé SSH pour enregistrer'));
                    }
                    this.refreshProfiles?.();
                    Main.notify(_('Clavier et souris'), state.id + ' · ' + armed +
                        (state.side === 'receive' ? '' : '\n' + _('Retour · Ctrl + Alt + Maj + Super gauches')));
                }
                this.update(state, text);
                this.read(state);
            } catch {
                this.stop(_('Partage interrompu'));
            }
        });
    }

    stop(reason = null) {
        this.cancelResume();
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
        if (state.proc?.wait_async && !this.destroyed) {
            this.draining = state.proc;
            state.proc.wait_async(null, (proc, result) => {
                let exited = false;
                try {
                    exited = proc.wait_finish(result);
                } catch {
                    // Keep the interlock closed if process exit cannot be confirmed.
                }
                if (this.destroyed || this.draining !== proc)
                    return;
                if (exited)
                    this.draining = null;
                this.cancelDisplayTimer('exitTimer');
                this.finishWait?.(exited);
                this.finishWait = null;
                if (!exited && this.restartProfile)
                    this.cancelResume();
                if (this.restartProfile || this.resumeProfile || this.needsSettle)
                    this.resumeWhenStable();
            });
        }
        if (state.signal)
            Main.sessionMode.disconnect(state.signal);
        this.icon.visible = this.stopRow.visible = false;
        this.refreshProfiles?.();
        if (reason && Main.sessionMode.currentMode === 'user')
            Main.notify(_('Clavier et souris'), reason);
    }

    destroy() {
        this.destroyed = true;
        for (const key of ['exitTimer', 'waitDisplay', 'settle'])
            this.cancelDisplayTimer(key);
        this.finishWait?.(false);
        this.finishWait = null;
        this.refreshProfiles = null;
        this.cancelRecent();
        this.layout?.force_exit();
        this.layout = null;
        this.cancelStartup();
        this.stop();
    }
}
