import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import {describeError} from './errors.js';

function run(args, token) {
    const flags = Gio.SubprocessFlags;
    const child = Gio.Subprocess.new(['distributed-desktops', ...args], flags.STDOUT_PIPE | flags.STDERR_PIPE);
    return new Promise((resolve, reject) => {
        child.communicate_utf8_async(null, token, (proc, result) => {
            try {
                const [, out, err] = proc.communicate_utf8_finish(result);
                if (!proc.get_successful())
                    throw new Error(err.trim().match(/^[A-Z_]+$/)?.[0] ?? 'UNKNOWN_OUTCOME');
                resolve(JSON.parse(out).state);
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
        this.quick = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this.quick);
        this.access = new PopupMenu.PopupMenuSection();
        shell.screens.item.menu.addMenuItem(this.access);
        this.watch = shell.settings.connect('changed::display-peers', () => this.permissions());
        this.permissions();
    }

    notify(text) {
        if (!this.shell.cancel?.is_cancelled() && this.shell.cancel)
            Main.notify(_('Écrans'), text);
    }

    sync(hosts) {
        this.targets = hosts.filter(([, , , rights]) =>
            rights.includes('route:lan') && rights.includes('workspaces.list'));
        this.draw();
    }

    draw() {
        this.quick.removeAll();
        const {screens} = this.shell;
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
                this.launch(request.ip);
            }));
            this.quick.addMenuItem(new this.Action(_('Refuser'), () => this.clear()));
        }
        if (screens.virtual)
            return;
        for (const [id, name] of this.targets) {
            const text = this.busy ? _('Connexion…') : _('Étendre sur') + ' ' + name.slice(0, 36);
            const row = new this.Action(text, () => this.connect(id));
            row.add_style_class_name('dd-extend');
            this.quick.addMenuItem(row);
        }
    }

    async connect(id) {
        const {screens, cancel} = this.shell;
        if (this.busy || screens.virtual || !this.targets.some(row => row[0] === id))
            return;
        const rdp = screens.rdp;
        if (!rdp || !rdp.get_boolean('enable')) {
            this.notify(_('Activez le partage du bureau sur ce poste, puis relancez l’extension d’écran.'));
            screens.open('gnome-control-center', 'system', 'remote-desktop');
            return;
        }
        if (rdp.get_string('screen-share-mode') !== 'extend' &&
            !rdp.set_string('screen-share-mode', 'extend'))
            return this.notify(_('Action indisponible sur ce poste'));
        this.busy = true;
        this.draw();
        try {
            const state = await run(['extend-display', id], cancel);
            if (cancel.is_cancelled())
                return;
            if (state === 'WAITING')
                this.notify(_('Sur l’autre poste, ouvrez Ordinateurs et choisissez Autoriser et connecter.'));
            else if (state === 'START_REQUESTED')
                this.notify(_('Connexion demandée. Vérifiez Remmina sur l’autre poste.'));
            else
                this.notify(_('Vérifiez la connexion sur l’autre poste.'));
        } catch (error) {
            if (!cancel.is_cancelled())
                this.notify(describeError(error, _));
        } finally {
            this.busy = false;
            if (!cancel.is_cancelled())
                this.draw();
        }
    }

    receive(peer, ip) {
        const key = peer + '@' + ip;
        if (this.shell.screens.virtual || this.pending || this.cooldown)
            return 'BUSY';
        if (this.shell.settings.get_strv('display-peers').includes(key)) {
            this.launch(ip);
            return 'START_REQUESTED';
        }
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

    launch(ip) {
        const token = this.shell.cancel;
        this.cooldown = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 15, () => {
            this.cooldown = 0;
            return GLib.SOURCE_REMOVE;
        });
        run(['screen-client', ip], token).catch(error => {
            if (!token.is_cancelled())
                this.notify(describeError(error, _));
        });
    }

    permissions() {
        this.access.removeAll();
        for (const key of this.shell.settings.get_strv('display-peers')) {
            this.access.addMenuItem(new this.Action(_('Révoquer l’accès écran') + ' · ' + key, () => {
                const current = this.shell.settings.get_strv('display-peers');
                this.shell.settings.set_strv('display-peers', current.filter(item => key !== item));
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

    destroy() {
        this.shell.settings.disconnect(this.watch);
        if (this.expiry)
            GLib.Source.remove(this.expiry);
        if (this.cooldown)
            GLib.Source.remove(this.cooldown);
    }
}
