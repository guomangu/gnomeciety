import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk';
import {gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export function command(args, body = null) {
    return new Promise((resolve, reject) => {
        const flags = Gio.SubprocessFlags;
        const child = Gio.Subprocess.new(['distributed-desktops', ...args],
            flags.STDOUT_PIPE | flags.STDERR_PIPE | (body ? flags.STDIN_PIPE : 0));
        child.communicate_utf8_async(body && JSON.stringify(body), null, (proc, result) => {
            try {
                const [, output, error] = proc.communicate_utf8_finish(result);
                if (args[0] === '--version') {
                    if (proc.get_if_exited() && proc.get_exit_status() === 2)
                        return resolve(_('Ancienne interface sans option de version'));
                    const match = output.trim().match(/^distributed-desktops ([0-9][A-Za-z0-9.+_-]{0,63})$/);
                    if (!proc.get_successful() || !match)
                        throw new Error('CLI_ERROR');
                    return resolve(match[1]);
                }
                if (args[0] === 'identity' && proc.get_if_exited() && proc.get_exit_status() === 2)
                    return resolve(null);
                if (!proc.get_successful() && !(['check-host', 'waypipe-check'].includes(args[0]) &&
                    proc.get_if_exited() && proc.get_exit_status() === 2))
                    throw new Error(error.trim().match(/^[A-Z_]+$/)?.[0] ?? 'CLI_ERROR');
                resolve(JSON.parse(output));
            } catch (err) {
                reject(err);
            }
        });
    });
}

async function localVersion() {
    if (!GLib.find_program_in_path('distributed-desktops'))
        return _('Commande distributed-desktops introuvable');
    try {
        return await command(['--version']);
    } catch {
        return _('Version locale indisponible');
    }
}

function explain(error) {
    const code = error.message;
    const messages = {
        WAYPIPE_INVITATION_REQUIRED: _('Envoyez une invitation avec Waypipe puis acceptez-la sur le poste distant dans « Invitations et accès entrants ». Waypipe donne un accès shell complet.'),
        WAYPIPE_KEY_MISSING: _('Choisissez la clé privée Waypipe existante dans le profil ou créez une invitation avec Waypipe.'),
        CONTROL_KEY_MISSING: _('Ouvrez le profil et sélectionnez la clé privée de contrôle déjà autorisée sur le poste distant.'),
        PAIR_WAYPIPE_FIRST: _('Ouvrez « Créer une invitation » et activez « Inclure Waypipe ». Vérifiez les droits avant de continuer.'),
        APP_NOT_FOUND: _('Vérifiez que l’application est installée sur le poste distant puis rechargez le catalogue.'),
        UNSUPPORTED_APP: _('Choisissez une application compatible indiquée par « Tester Waypipe ».'),
        WAYPIPE_START_FAILED: _('Vérifiez la session Wayland locale et lancez « Tester Waypipe » avant de réessayer.'),
        PEER_UPGRADE_REQUIRED: _('Mettez à jour le compagnon sur le poste distant puis relancez le test.'),
        DENIED: _('Accès refusé. Vérifiez les autorisations du profil local et les accès entrants sur le poste distant.'),
        PROFILE_CHANGED: _('Le profil a changé. Actualisez les ordinateurs puis relancez le test.'),
        NO_SUPPORTED_APP: _('Vérifiez sur le poste distant Calculatrice GNOME avec dbus-run-session ou Steam avec Xwayland Satellite.'),
        LOCAL_WAYPIPE_MISSING: _('Vérifiez Waypipe et la session Wayland locale.'),
        REMOTE_WAYPIPE_MISSING: _('Installez Waypipe sur le poste distant.'),
        WAYPIPE_SSH_FAILED: _('Vérifiez la clé Waypipe et la version du compagnon distant.'),
        SSH_AUTH_DENIED: _('Authentification SSH refusée. Vérifiez le compte et la clé autorisée sur l’autre poste.'),
        SSH_REFUSED: _('Connexion refusée. Vérifiez que le service SSH écoute sur l’autre poste.'),
        HOST_OFFLINE: _('Poste injoignable. Vérifiez son alimentation, le câble et la route privée.'),
        HOST_KEY_CHANGED: _('Identité SSH modifiée. Comparez les empreintes avant de réessayer.'),
        PREREQUISITES: _('Vérifiez les prérequis indiqués ci-dessous.'),
        MISSING_PERMISSIONS: _('Vérifiez les droits sur le poste distant.'),
        INVALID_CONFIG: _('Le compagnon a refusé la configuration. Vérifiez les profils enregistrés.'),
        ROUTE_MISMATCH: _('Vérifiez le réseau privé et son interface.'),
        HOST_EXISTS: _('Cet identifiant existe déjà.'),
        HOST_NOT_CONFIGURED: _('Rechargez la liste des ordinateurs.'),
    };
    return messages[code] ?? (/^[A-Z_]+$/.test(code) ? code :
        _('Impossible de joindre le compagnon. Vérifiez son installation.'));
}

function group(page, title, description = '') {
    const section = new Adw.PreferencesGroup({title, description});
    page.add(section);
    return section;
}

function action(section, title, icon, callback, subtitle = '') {
    const row = new Adw.ActionRow({title, subtitle, use_markup: false, activatable: true});
    row.add_prefix(new Gtk.Image({icon_name: icon}));
    row.add_suffix(new Gtk.Image({icon_name: 'go-next-symbolic'}));
    row.connect('activated', callback);
    section.add(row);
    return row;
}

export function validateProfile(target, data) {
    const printable = value => typeof value === 'string' && value.trim() &&
        [...value].length <= 256 && !/[\p{C}\p{Z}]/u.test(value.replaceAll(' ', ''));
    if (!target || !/^[a-zA-Z0-9_][a-zA-Z0-9_.:-]{0,127}$/.test(target))
        return _('Utilisez un identifiant simple sans espace, par exemple acer.');
    if (!printable(data.name))
        return _('Saisissez un nom affiché de 1 à 256 caractères.');
    if (!data.user || !/^[A-Za-z_][A-Za-z0-9_-]{0,63}$/.test(data.user))
        return _('Indiquez le compte SSH seul, sans adresse ni espace.');
    if (!data.interface || !/^[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}$/.test(data.interface))
        return _('Vérifiez le nom de l’interface locale (15 caractères maximum).');
    const parts = (data.address ?? '').split('.');
    if (parts.length !== 4 || parts.some(x => !/^(0|[1-9][0-9]{0,2})$/.test(x) || Number(x) > 255))
        return _('Saisissez une adresse IPv4 valide.');
    const [first, second] = parts.map(Number);
    if (first === 100 && second >= 64 && second <= 127) {
        if (!data.wan_enabled)
            return _('Cette adresse nécessite le mode réseau privé distant.');
    } else if (first !== 10 && !(first === 172 && second >= 16 && second <= 31) &&
        !(first === 192 && second === 168)) {
        return _('Utilisez une adresse IPv4 privée.');
    }
    for (const key of ['control_key', 'waypipe_key']) {
        let path = data[key] ?? '';
        if (!path.trim()) {
            if (key === 'control_key')
                return _('Indiquez le chemin de la clé de contrôle.');
            if (data.permissions?.includes('app.prepare'))
                return _('Le lancement d’applications nécessite une clé Waypipe.');
            delete data[key];
            continue;
        }
        if (path.startsWith('~/'))
            path = GLib.get_home_dir() + path.slice(1);
        const title = key === 'control_key' ? _('Clé de contrôle') : _('Clé Waypipe');
        if (!path.startsWith('/') || !printable(path) || /[%$]/.test(path) ||
            path.split('/').includes('..') || path.endsWith('/') || path.endsWith('/.'))
            return title + ' · ' + _('Indiquez un fichier avec un chemin absolu ou commençant par ~/.');
        if (/\.pub$/i.test(path))
            return title + ' · ' + _('Choisissez la clé privée, sans extension .pub.');
        data[key] = GLib.canonicalize_filename(path, null).replace(/^\/+/u, '/');
    }
    if (data.control_key === data.waypipe_key)
        return _('Choisissez deux clés distinctes pour le contrôle et Waypipe.');
    if (data.validated_source && !printable(data.validated_source))
        return _('Vérifiez la source isolée (256 caractères maximum).');
    return null;
}

function editor(window, refresh, id = '', host = {}) {
    const dialog = new Adw.PreferencesDialog({title: id || _('Ajouter un ordinateur'),
        content_width: 580, content_height: 650, search_enabled: false});
    const page = new Adw.PreferencesPage();
    dialog.add(page);
    const network = group(page, _('Connexion'), _('Seule la configuration locale sera modifiée.'));
    const entries = {};
    function field(section, key, title, value = host[key] ?? '') {
        const row = new Adw.EntryRow({title, text: value});
        section.add(row);
        entries[key] = row;
        return row;
    }
    field(network, 'id', _('Identifiant unique'), id).editable = !id;
    field(network, 'name', _('Nom affiché'));
    field(network, 'address', _('Adresse IPv4 privée'));
    field(network, 'interface', _('Interface réseau locale'));
    field(network, 'user', _('Compte SSH distant'));
    const wan = new Adw.SwitchRow({title: _('Réseau privé distant'),
        subtitle: _('Aucune bascule automatique'), active: host.wan_enabled ?? false});
    network.add(wan);
    const keys = group(page, _('Identités SSH'),
        _('Indiquez le chemin des clés privées existantes, par exemple ~/.ssh/id_ed25519. Ne collez jamais leur contenu. Toute nouvelle clé de contrôle sera créée sans phrase secrète.'));
    function keyField(key, title) {
        const input = field(keys, key, title);
        const choose = new Gtk.Button({label: _('Choisir un fichier existant') + ' · ' +
            (key === 'control_key' ? _('Clé de contrôle') : _('Clé Waypipe'))});
        keys.add(choose);
        choose.connect('clicked', () => {
            if (input.text.trim()) {
                dialog.add_toast(new Adw.Toast({title: _('Effacez le champ pour choisir une autre clé.')}));
                return;
            }
            const picker = new Gtk.FileDialog({title});
            picker.set_initial_folder(Gio.File.new_for_path(GLib.get_home_dir() + '/.ssh'));
            picker.open(dialog.get_root(), null, (fileDialog, result) => {
                try {
                    const path = fileDialog.open_finish(result).get_path();
                    if (!path || /\.pub$/i.test(path)) {
                        dialog.add_toast(new Adw.Toast({title: _('Choisissez la clé privée, sans extension .pub.')}));
                        return;
                    }
                    if (!input.text.trim())
                        input.text = path;
                } catch (error) {
                    if (!error.matches?.(Gtk.DialogError, Gtk.DialogError.DISMISSED))
                        dialog.add_toast(new Adw.Toast({title: _('Impossible de sélectionner ce fichier.')}));
                }
            });
        });
    }
    keyField('control_key', _('Clé de contrôle'));
    if (!host.control_key) {
        const generate = new Gtk.Button({label: _('Créer ou réutiliser une clé de contrôle dédiée')});
        keys.add(generate);
        generate.connect('clicked', async () => {
            const target = entries.id.text.trim();
            if (!/^[A-Za-z0-9_-]{1,48}$/.test(target)) {
                dialog.add_toast(new Adw.Toast({title: _('Alias limité à 48 caractères ASCII (lettres, chiffres, tirets et tirets bas).')}));
                return;
            }
            if (entries.control_key.text.trim()) {
                dialog.add_toast(new Adw.Toast({title: _('Une clé est déjà renseignée.')}));
                return;
            }
            page.sensitive = dialog.can_close = false;
            try {
                const result = await command(['pair', 'key'], {host: target});
                entries.control_key.text = result.control_key;
            } catch (error) {
                dialog.add_toast(new Adw.Toast({title: explain(error)}));
            } finally {
                page.sensitive = dialog.can_close = true;
            }
        });
    }
    keyField('waypipe_key', _('Clé Waypipe (facultative sauf pour lancer des applications)'));
    const grants = group(page, _('Autorisations demandées'),
        _('L’hôte doit également accorder chaque droit.'));
    const switches = new Map();
    for (const [key, title] of [
        ['catalog.list', _('Consulter le catalogue')],
        ['app.prepare', _('Lancer des applications')],
        ['workspaces.list', _('Lister les bureaux')],
        ['workspace.activate', _('Changer de bureau')],
        ['view.open', _('Ouvrir le client de diffusion')],
    ]) {
        const row = new Adw.SwitchRow({title, active: host.permissions?.includes(key) ?? false});
        grants.add(row);
        switches.set(key, row);
    }
    field(grants, 'validated_source', _('Source isolée vérifiée (facultatif)'));
    const footer = group(page, '');
    const save = new Gtk.Button({label: _('Enregistrer'), css_classes: ['suggested-action', 'pill'],
        halign: Gtk.Align.CENTER});
    footer.add(save);
    save.connect('clicked', async () => {
        const target = id || entries.id.text.trim();
        const data = {...host, wan_enabled: wan.active};
        const optional = ['waypipe_key', 'validated_source'];
        for (const [key, row] of Object.entries(entries)) {
            if (key === 'id' || row.text === host[key])
                continue;
            if (!row.text.trim() && optional.includes(key))
                delete data[key];
            else
                data[key] = row.text.trim();
        }
        data.permissions = (host.permissions ?? []).filter(key => !switches.has(key));
        for (const [key, row] of switches) {
            if (row.active)
                data.permissions.push(key);
        }
        const problem = validateProfile(target, data);
        if (problem) {
            dialog.add_toast(new Adw.Toast({title: problem}));
            return;
        }
        page.sensitive = false;
        dialog.can_close = false;
        try {
            const response = await command(['save-host', target, ...(id ? ['--replace'] : [])], data);
            if (response.saved !== true)
                throw new Error('CLI_ERROR');
            dialog.force_close();
            window.add_toast(new Adw.Toast({title: _('Profil enregistré')}));
            refresh();
        } catch (error) {
            page.sensitive = true;
            dialog.can_close = true;
            dialog.add_toast(new Adw.Toast({title: explain(error)}));
        }
    });
    dialog.present(window);
}

function checks(section, id) {
    const report = new Adw.ActionRow({title: _('Aucune vérification effectuée'), use_markup: false});
    const buttons = [];
    async function test(connect) {
        buttons.forEach(row => row.sensitive = false);
        report.title = _('Vérification en cours…');
        report.subtitle = '';
        try {
            const result = await command(['check-host', id, ...(connect ? ['--connect'] : [])]);
            report.title = result.simulation ? _('Simulation') : connect ?
                _('Diagnostic SSH') : _('Diagnostic local');
            const errors = Object.entries(result.checks ?? {})
                .filter(([, value]) => !['available', 'listed'].includes(value))
                .map(([key, value]) => key + ' · ' + value);
            const details = new Set();
            if (result.control_ready && !result.ready)
                details.add(connect ? _('Contrôle SSH disponible') : _('Contrôle prêt pour un test SSH'));
            const checks = result.checks ?? {};
            const missing = (result.missing ?? []).filter(right => right !== 'app.prepare');
            if (result.error && !(result.error === 'MISSING_PERMISSIONS' && !missing.length &&
                result.missing?.includes('app.prepare')))
                details.add(explain(new Error(result.error)));
            if (checks.control_key === 'missing')
                details.add(explain(new Error('CONTROL_KEY_MISSING')));
            if (checks.waypipe_key === 'missing')
                details.add(explain(new Error('WAYPIPE_KEY_MISSING')));
            if (checks.waypipe_key === 'shared_identity')
                details.add(_('Choisissez deux clés distinctes pour le contrôle et Waypipe.'));
            if (checks.waypipe === 'missing')
                details.add(explain(new Error('LOCAL_WAYPIPE_MISSING')));
            if (result.missing?.includes('app.prepare'))
                details.add(explain(new Error('WAYPIPE_INVITATION_REQUIRED')));
            report.subtitle = result.ready ? _('Vérification réussie') :
                [...details, ...errors, ...missing].join('\n');
            if (connect && (result.peer === 'responded' || result.peer === 'simulated')) {
                const version = result.peer_version;
                const displayed = typeof version === 'string' && /^[0-9][A-Za-z0-9.+_-]{0,63}$/.test(version)
                    ? version : _('Version non communiquée');
                report.subtitle += '\n' + _('Compagnon distant') + ' · ' + displayed;
            }
        } catch (error) {
            report.title = _('Vérification impossible');
            report.subtitle = explain(error);
        } finally {
            buttons.forEach(row => row.sensitive = true);
        }
    }
    buttons.push(action(section, _('Vérifier sur ce poste'), 'computer-symbolic',
        () => test(false), _('Sans connexion à l’hôte')));
    buttons.push(action(section, _('Tester la connexion SSH'), 'network-server-symbolic',
        () => test(true), _('Contacter l’hôte et vérifier les droits')));
    buttons.push(action(section, _('Tester Waypipe'), 'network-transmit-receive-symbolic', async () => {
        buttons.forEach(row => row.sensitive = false);
        report.title = _('Vérification en cours…');
        report.subtitle = '';
        try {
            const result = await command(['waypipe-check', id]);
            report.title = result.ready ? _('Deux connexions SSH vérifiées') : _('Waypipe indisponible');
            report.subtitle = result.ready ? result.apps.join(' · ') :
                [result.control && _('Contrôle SSH disponible'), explain(new Error(result.error))]
                    .filter(Boolean).join('\n');
        } catch (error) {
            report.title = _('Vérification impossible');
            report.subtitle = explain(error);
        } finally {
            buttons.forEach(row => row.sensitive = true);
        }
    }, _('Vérifier les deux clés et les outils sans lancer de fenêtre')));
    section.add(report);
}

function identitySection(page, window) {
    const section = group(page, _('Mon identité'),
        _('Sur l’autre poste, choisissez un alias pour cet ordinateur. Copier ces informations ne donne aucun droit d’accès.'));
    const rows = [];
    function show(title, value) {
        const row = new Adw.ActionRow({title, use_markup: false});
        if (typeof value === 'string' && value.length) {
            row.subtitle = value;
            const copy = new Gtk.Button({
                icon_name: 'edit-copy-symbolic', css_classes: ['flat'],
                valign: Gtk.Align.CENTER, tooltip_text: _('Copier') + ' · ' + title,
            });
            copy.connect('clicked', () => {
                copy.get_clipboard().set(value);
                window.add_toast(new Adw.Toast({title: _('Copié') + ' · ' + title}));
            });
            row.add_suffix(copy);
            row.activatable_widget = copy;
        }
        section.add(row);
        rows.push(row);
    }
    return async () => {
        rows.splice(0).forEach(row => section.remove(row));
        try {
            const data = await command(['identity']);
            if (!data) {
                show(_('Mettez à jour le compagnon pour afficher votre identité.'));
                return;
            }
            show(_('Nom de cet ordinateur'), data.machine);
            show(_('Compte SSH'), data.user);
            if (!data.addresses?.length)
                show(data.addresses === null ? _('Interfaces indisponibles') : _('Aucune adresse privée'));
            for (const {interface: device, address} of data.addresses ?? []) {
                show(_('Adresse IPv4 privée') + ' · ' + device, address);
                show(_('Interface réseau locale'), device);
            }
            if (data.fingerprint)
                show(_('Empreinte publique du serveur SSH Ed25519'), data.fingerprint);
            else
                show(_('Empreinte SSH Ed25519 indisponible'));
        } catch {
            show(_('Identité locale indisponible'));
        }
    };
}

export function machines(window) {
    const page = new Adw.PreferencesPage({title: _('Ordinateurs'), icon_name: 'computer-symbolic'});
    window.add(page);
    const refreshIdentity = identitySection(page, window);
    const top = group(page, _('Mes ordinateurs'));
    const cli = new Adw.ActionRow({title: _('Commande locale'), use_markup: false});
    top.add(cli);
    const create = action(top, _('Ajouter un ordinateur'), 'list-add-symbolic',
        () => editor(window, refresh));
    async function openPairing(host = null, device = null) {
        try {
            const {pairing} = await import('./pairing.js');
            pairing(window, refresh, command, host, device, explain);
        } catch {
            window.add_toast(new Adw.Toast({title: _('Assistant indisponible')}));
        }
    }
    action(top, _('Invitations et accès entrants'), 'system-users-symbolic', () => openPairing());
    const reload = action(top, _('Actualiser'), 'view-refresh-symbolic', refresh);
    const groups = [];
    async function refresh() {
        create.sensitive = reload.sensitive = false;
        groups.splice(0).forEach(item => page.remove(item));
        top.description = cli.subtitle = _('Chargement…');
        const version = localVersion();
        const identity = refreshIdentity();
        try {
            const {hosts} = await command(['profiles']);
            const ids = Object.keys(hosts).sort();
            top.description = ids.length ? _('Choisissez un profil à modifier ou à vérifier.') :
                _('Ajoutez votre premier hôte pour accéder à ses applications et bureaux.');
            for (const id of ids) {
                const host = hosts[id];
                const section = group(page, id);
                groups.push(section);
                const route = host.wan_enabled ? _('Réseau privé distant') : _('Réseau local');
                action(section, host.name, 'document-edit-symbolic',
                    () => editor(window, refresh, id, host), route + ' · ' + host.address);
                action(section, _('Créer une invitation'), 'mail-send-symbolic', () => openPairing(id, host.interface));
                checks(section, id);
            }
            create.sensitive = true;
        } catch (error) {
            top.description = explain(error);
        } finally {
            cli.subtitle = await version;
            await identity;
            reload.sensitive = true;
        }
    }
    refresh();
}
