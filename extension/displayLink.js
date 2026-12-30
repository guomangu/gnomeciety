import Meta from 'gi://Meta';
import {DisplayHandoff} from './fullscreen.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import {describeError} from './errors.js';

function connectionWindows() {
    return global.get_window_actors().map(a => a.meta_window).filter(w =>
        w && w.get_window_type() === Meta.WindowType.NORMAL && !w.get_transient_for() &&
        /^(org\.remmina\.)?remmina$/i.test(w.get_gtk_application_id() || w.get_wm_class() || ''));
}

export function run(args, token) {
    const flags = Gio.SubprocessFlags;
    const child = Gio.Subprocess.new(['distributed-desktops', ...args], flags.STDOUT_PIPE | flags.STDERR_PIPE);
    return new Promise((resolve, reject) => {
        child.communicate_utf8_async(null, token, (proc, result) => {
            try {
                if (token.is_cancelled()) {
                    proc.force_exit();
                    throw new Error('CANCELLED');
                }
                const [, out, err] = proc.communicate_utf8_finish(result);
                if (!proc.get_successful())
                    throw new Error(err.trim().match(/^[A-Z_]+$/)?.[0] ?? 'UNKNOWN_OUTCOME');
                resolve(JSON.parse(out));
            } catch (e) {
                reject(e);
            }
        });
    });
}

export class DisplayLink {
    constructor(shell, menu, Action) {
        this.shell = shell;
        this.Action = Action;
        this.targets = [];
        this.hostActions = new Map();
        this.quick = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this.quick);
        this.access = new PopupMenu.PopupMenuSection();
        shell.screens.item.menu.addMenuItem(this.access);
        this.watch = shell.settings.connect('changed::display-peers', () => this.permissions());
        this.watchSend = shell.settings.connect('changed::rdp-send', () => this.permissions());
        this.permissions();
    }

    notify(text) {
        if (!this.shell.cancel?.is_cancelled() && this.shell.cancel)
            Main.notify(_('Écrans'), text);
    }

    sync(hosts) {
        this.hostActions.clear();
        this.targets = hosts.filter(([, , , rights]) =>
            rights.includes('route:lan') && rights.includes('workspaces.list'));
        this.permissions();
        this.draw();
    }

    sends(id) {
        return this.shell.settings.get_strv('rdp-send').some(pin => pin.startsWith(id + '@'));
    }

    draw() {
        this.quick.removeAll();
        if (this.pending) {
            const request = this.pending;
            const name = request.peer + ' · ' + request.ip;
            this.quick.addMenuItem(new this.Action(_('Autoriser et connecter') + ' · ' + name, () => {
                if (this.pending !== request)
                    return;
                this.clear();
                try {
                    this.shell.bridge._check();
                } catch {
                    return this.notify(_('Accès indisponible. Vérifiez le partage de bureaux.'));
                }
                const keys = this.shell.settings.get_strv('display-peers');
                if (!this.shell.settings.set_strv('display-peers', [...new Set([...keys, request.key])]))
                    return this.notify(_('Impossible de mémoriser cet accord.'));
                this.permissions();
                this.launch(request.ip, request.key);
            }));
            this.quick.addMenuItem(new this.Action(_('Refuser'), () => this.clear()));
        }
        for (const id of this.resume?.records.keys() ?? []) {
            this.quick.addMenuItem(new this.Action(_('Oublier la reprise de cet écran') + ' · ' + id,
                () => this.resume.forget(id)));
        }
        for (const row of this.hostActions.values())
            this.updateAction(row);
    }

    updateAction(row) {
        row.visible = this.resume ? this.resume.canAdd(row.peer) : !this.shell.screens.virtual;
        row.label.text = this.busy ? _('Connexion…') : _('Étendre l’écran');
    }

    addHost(menu, id) {
        if (!this.targets.some(target => target[0] === id))
            return;
        const row = new this.Action(_('Étendre l’écran'), () => this.connect(id));
        row.add_style_class_name('dd-extend');
        row.peer = id;
        this.hostActions.set(id, row);
        menu.addMenuItem(row);
        this.updateAction(row);
    }

    async connect(id, record = null) {
        const {screens, cancel, inputShare} = this.shell;
        const before = screens.connectors?.slice();
        const alongside = screens.virtual === true && this.resume?.canAdd(id);
        if (this.busy || inputShare.transition || (screens.virtual && !alongside) || this.resume?.pending ||
            !this.targets.some(row => row[0] === id))
            return;
        const rdp = screens.rdp;
        if (!rdp || !rdp.get_boolean('enable')) {
            this.notify(_('Activez le partage du bureau sur ce poste, puis relancez l’extension d’écran.'));
            screens.open('gnome-control-center', 'system', 'remote-desktop');
            return;
        }
        const inOverview = Main.overview.visible;
        this.busy = true;
        this.draw();
        let state;
        try {
            const stopped = alongside ? !inputShare.draining && !inputShare.session
                : await inputShare.pauseForDisplay();
            if (cancel.is_cancelled())
                return;
            if (!stopped)
                return this.notify(_('Arrêt du partage en attente ou écran indisponible. Réessayez dans quelques secondes.'));
            if (screens.virtual !== Boolean(alongside) || !this.targets.some(row => row[0] === id) ||
                !rdp.get_boolean('enable') || Main.sessionMode.currentMode !== 'user' || Main.sessionMode.isLocked)
                return this.notify(_('Action indisponible sur ce poste'));
            if (record && (!this.resume?.enabled() || this.resume.records.get(id) !== record ||
                !this.resume.canAdd(id) || rdp.get_string('screen-share-mode') !== 'extend'))
                return;
            if (rdp.get_string('screen-share-mode') !== 'extend' &&
                !rdp.set_string('screen-share-mode', 'extend'))
                return this.notify(_('Action indisponible sur ce poste'));
            const args = ['extend-display', id];
            if (alongside)
                args.push('--alongside');
            if (record) {
                args.push('--restore-pin', record.pin);
            } else if (this.resume?.enabled()) {
                args.push('--remember');
            }
            if (!record && this.sends(id))
                args.push('--sync-rdp');
            const reply = await run(args, cancel);
            state = reply.state;
            if (cancel.is_cancelled())
                return;
            if (!record || this.resume?.records.get(id) === record)
                this.resume?.requested(id, reply, before);
            if (record)
                return;
            if (inOverview && state === 'START_REQUESTED' && Main.overview.visible)
                Main.overview.hide();
            if (state === 'BUSY')
                this.notify(_('Écran déjà utilisé ou connexion en cours. Réessayez dans quelques secondes.'));
            else if (state === 'WAITING')
                this.notify(_('Sur l’autre poste, ouvrez Ordinateurs et choisissez Autoriser et connecter.'));
            else if (state === 'START_REQUESTED')
                this.notify(_('Connexion demandée. Vérifiez Remmina sur l’autre poste.'));
            else
                this.notify(_('Vérifiez la connexion sur l’autre poste.'));
        } catch (error) {
            if (record)
                throw error;
            if (!cancel.is_cancelled())
                this.notify(describeError(error, _));
        } finally {
            if (!alongside)
                inputShare.finishDisplay(state);
            this.busy = false;
            if (!cancel.is_cancelled())
                this.draw();
        }
    }

    receive(peer, ip, automatic = false) {
        const key = peer + '@' + ip;
        if (this.shell.screens.virtual !== false || this.pending || this.cooldown)
            return 'BUSY';
        if (this.shell.settings.get_strv('display-peers').includes(key)) {
            this.launch(ip, key, automatic);
            return 'START_REQUESTED';
        }
        if (automatic)
            return 'BUSY';
        this.pending = {peer, ip, key};
        this.expiry = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 120, () => {
            this.expiry = 0;
            this.clear();
            return GLib.SOURCE_REMOVE;
        });
        this.draw();
        this.notify(peer + ' · ' + ip + '\n' + _('Autoriser ce poste à ouvrir son bureau ici avec Remmina ? Accord mémorisé dans Écrans.'));
        return 'WAITING';
    }

    launch(ip, key, automatic = false) {
        const token = this.shell.cancel;
        this.cooldown = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 15, () => {
            this.cooldown = 0;
            return GLib.SOURCE_REMOVE;
        });
        const handoff = new DisplayHandoff(connectionWindows, win => Main.activateWindow(win));
        const args = ['screen-client', ip];
        if (automatic)
            args.push('--saved-only');
        run(args, token).then(({profile}) => {
            if (token.is_cancelled())
                return;
            this.stopHandoff();
            this.handoff = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 250, () => {
                try {
                    this.shell.bridge._check();
                    if (!this.shell.settings.get_strv('display-peers').includes(key))
                        throw new Error('DENIED');
                    const status = handoff.tick(global.display.focus_window, profile);
                    if (status === 'wait')
                        return GLib.SOURCE_CONTINUE;
                    if (status === 'timeout')
                        this.notify(_('Vérifiez la connexion et le plein écran dans Remmina.'));
                } catch {
                    // Session locked, grant withdrawn or window already closed.
                }
                this.handoff = 0;
                return GLib.SOURCE_REMOVE;
            });
        }).catch(error => {
            if (!token.is_cancelled())
                this.notify(describeError(error, _));
        });
    }

    permissions() {
        this.access.removeAll();
        const {settings, cancel} = this.shell;
        const ids = new Set(this.targets.map(([id]) => id));
        for (const pin of settings.get_strv('rdp-send')) {
            if (pin.includes('@') && /^[a-f0-9]{64}$/.test(pin.split('@')[1]))
                ids.add(pin.split('@')[0]);
        }
        for (const id of ids) {
            const enabled = this.sends(id);
            const confirming = this.confirmId === id && !enabled;
            const label = enabled ? _('Arrêter l’envoi du mot de passe RDP') : confirming
                ? _('Confirmer l’envoi à chaque connexion') : _('Envoyer le mot de passe RDP à chaque connexion');
            this.access.addMenuItem(new this.Action(label + ' · ' + id, async () => {
                try {
                    if (!enabled && !confirming) {
                        this.stopConfirm();
                        this.confirmId = id;
                        this.confirmTimer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 15, () => {
                            this.confirmTimer = 0;
                            this.confirmId = null;
                            this.permissions();
                            return GLib.SOURCE_REMOVE;
                        });
                        this.permissions();
                        this.notify(_('Ce poste pourra accéder à votre bureau. Cliquez à nouveau pour confirmer.') + ' ' + id);
                        return;
                    }
                    if (confirming && this.confirmId !== id)
                        return;
                    this.stopConfirm();
                    this.permissions();
                    await run(['rdp-sync', id, enabled ? 'deny' : 'allow'], cancel);
                    if (!cancel.is_cancelled()) {
                        this.permissions();
                        this.notify(enabled ? _('Envoi arrêté. Le profil Remmina conserve le dernier mot de passe.') :
                            _('Sur l’autre poste, autorisez la mise à jour de Remmina dans Écrans.'));
                    }
                } catch (error) {
                    this.notify(describeError(error, _));
                }
            }));
        }
        for (const key of settings.get_strv('display-peers')) {
            const clear = () => settings.get_strv('rdp-receive').filter(k => k !== key);
            this.access.addMenuItem(new this.Action(_('Révoquer l’accès écran') + ' · ' + key, () => {
                const current = this.shell.settings.get_strv('display-peers');
                settings.set_strv('rdp-receive', clear());
                this.shell.settings.set_strv('display-peers', current.filter(item => key !== item));
                this.permissions();
            }));
            const enabled = settings.get_strv('rdp-receive').includes(key);
            const label = enabled ? _('Bloquer la mise à jour de Remmina') : _('Autoriser la mise à jour du mot de passe Remmina');
            this.access.addMenuItem(new this.Action(label + ' · ' + key, () => {
                if (!settings.set_strv('rdp-receive', enabled ? clear() : [...clear(), key]))
                    this.notify(_('Impossible de mémoriser cet accord.'));
                this.permissions();
            }));
        }
    }

    clear() {
        if (this.expiry)
            GLib.Source.remove(this.expiry);
        this.pending = null;
        this.expiry = 0;
        this.draw();
    }

    stopHandoff() {
        if (this.handoff)
            GLib.Source.remove(this.handoff);
        this.handoff = 0;
    }

    stopConfirm() {
        if (this.confirmTimer)
            GLib.Source.remove(this.confirmTimer);
        this.confirmTimer = 0;
        this.confirmId = null;
    }

    destroy() {
        this.resume?.destroy();
        this.hostActions.clear();
        this.stopHandoff();
        this.stopConfirm();
        this.shell.settings.disconnect(this.watch);
        this.shell.settings.disconnect(this.watchSend);
        if (this.expiry)
            GLib.Source.remove(this.expiry);
        if (this.cooldown)
            GLib.Source.remove(this.cooldown);
    }
}
