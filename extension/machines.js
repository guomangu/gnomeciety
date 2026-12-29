import {describeError} from './errors.js';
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
                if (!proc.get_successful() && !(['check-host', 'waypipe-check', 'doctor'].includes(args[0]) &&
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

const explain = error => describeError(error, _);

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
                return _('Décochez « Lancer des applications », enregistrez puis créez une invitation avec Waypipe.');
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
    if (data.permissions?.includes('workspace.activate') && !data.permissions.includes('workspaces.list'))
        return _('Pour changer de bureau, cochez aussi « Lister les bureaux ».');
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
    field(network, 'name', id ? _('Nom affiché') : _('Nom affiché · identifiant si vide'));
    field(network, 'address', _('Adresse IPv4 privée'));
    field(network, 'interface', id ? _('Interface réseau locale') : _('Interface locale · automatique si vide'));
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
            const previous = input.text;
            const picker = new Gtk.FileDialog({title});
            picker.set_initial_folder(Gio.File.new_for_path(GLib.get_home_dir() + '/.ssh'));
            picker.open(dialog.get_root(), null, (fileDialog, result) => {
                try {
                    const path = fileDialog.open_finish(result).get_path();
                    if (!path || /\.pub$/i.test(path)) {
                        dialog.add_toast(new Adw.Toast({title: _('Choisissez la clé privée, sans extension .pub.')}));
                        return;
                    }
                    if (input.text === previous)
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
            if (!/^[A-Za-z0-9_][A-Za-z0-9_-]{0,47}$/.test(target)) {
                dialog.add_toast(new Adw.Toast({title: _('Alias de 1 à 48 lettres ASCII, chiffres, tirets ou tirets bas, sans tiret initial.')}));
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
    const help = new Adw.ActionRow({title: _('Pour ajouter Waypipe, enregistrez le profil puis choisissez « Créer une invitation ».')});
    grants.add(help);
    const launch = switches.get('app.prepare');
    const updateHelp = () => {
        help.visible = !entries.waypipe_key.text.trim() && !launch.active;
    };
    entries.waypipe_key.connect('changed', updateHelp);
    launch.connect('notify::active', updateHelp);
    updateHelp();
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
        if (!id && !data.name)
            data.name = entries.name.text = target;
        if (!id && !data.interface && !wan.active && data.address) {
            page.sensitive = dialog.can_close = false;
            try {
                const route = await command(['suggest-interface', data.address]);
                if (route.interface)
                    data.interface = entries.interface.text = route.interface;
            } catch {
                // Local routing may be inaccessible. Keep the manual field usable.
            } finally {
                page.sensitive = dialog.can_close = true;
            }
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

function checks(section, id, host) {
    const advanced = new Adw.ExpanderRow({title: _('Diagnostic avancé')});
    const report = new Adw.ActionRow({title: _('Aucune vérification effectuée'), use_markup: false});
    const buttons = [];
    async function test(connect) {
        buttons.forEach(row => row.sensitive = false);
        report.title = _('Vérification en cours…');
        report.subtitle = '';
        technical.visible = false;
        try {
            const result = await command(['check-host', id, ...(connect ? ['--connect'] : [])]);
            report.title = result.simulation ? _('Simulation') : connect ?
                _('Diagnostic SSH') : _('Diagnostic local');
            const errors = Object.entries(result.checks ?? {})
                .filter(([, value]) => !['available', 'listed'].includes(value))
                .map(([key, value]) => key + ' · ' + value);
            technical.subtitle = [...errors, ...(result.missing ?? [])].join('\n');
            technical.visible = Boolean(technical.subtitle);
            const details = new Set();
            if (result.control_ready && !result.ready)
                details.add(connect ? _('Contrôle SSH disponible') : _('Contrôle prêt pour un test SSH'));
            const checks = result.checks ?? {};
            const missing = (result.missing ?? []).filter(right => right !== 'app.prepare');
            if (result.error && !(result.error === 'MISSING_PERMISSIONS' && !missing.length &&
                result.missing?.includes('app.prepare')))
                details.add(explain(new Error(result.error)));
            if (checks.known_hosts && checks.known_hosts !== 'listed')
                details.add(_('Vérifiez l’empreinte du serveur dans Réglages avant de vous connecter.'));
            if (checks.ssh === 'missing')
                details.add(_('Installez le client OpenSSH sur ce poste.'));
            if (checks.transport === 'unavailable')
                details.add(_('Vérifiez le câble et l’interface locale.'));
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
            const names = {'catalog.list': _('Consulter le catalogue'),
                'workspaces.list': _('Lister les bureaux'), 'workspace.activate': _('Changer de bureau')};
            for (const right of missing)
                details.add(names[right] ?? _('Vérifiez les droits sur le poste distant.'));
            report.subtitle = result.ready ? _('Vérification réussie') :
                [...details].join('\n') || _('Consultez le diagnostic avancé.');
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

    buttons.push(action(section, _('Tester la connexion SSH'), 'network-server-symbolic',
        () => test(true), _('Contacter l’hôte et vérifier les droits')));
    if (host.permissions.includes('app.prepare')) {
        buttons.push(action(section, _('Tester Waypipe'), 'network-transmit-receive-symbolic', async () => {
            buttons.forEach(row => row.sensitive = false);
            report.title = _('Vérification en cours…');
            report.subtitle = '';
            technical.visible = false;
            try {
                const result = await command(['waypipe-check', id]);
                report.title = result.ready ? _('Deux connexions SSH vérifiées') : _('Waypipe indisponible');
                report.subtitle = result.ready ? (result.catalog_launch ? _('Applications graphiques du catalogue') : result.apps.join(' · ')) :
                    [result.control && _('Contrôle SSH disponible'), explain(new Error(result.error))]
                        .filter(Boolean).join('\n');
                if (result.ready) {
                    if (result.borderlands_shortcut)
                        report.subtitle += '\n' + _('Raccourci Steam de Borderlands 2 reconnu');
                    if (result.game_cloud_prompt)
                        report.subtitle += '\n' + _('Steam Cloud a demandé une décision. Vérifiez la fenêtre Steam avant de relancer.');
                    if (result.borderlands_running === true)
                        report.subtitle += '\n' + _('Processus de Borderlands 2 détecté sur le poste distant.');
                    else if (result.game_launcher)
                        report.subtitle += '\n' + _('Lanceur du jeu actif, exécutable du jeu non détecté.');
                    else if (result.game_helper)
                        report.subtitle += '\n' + _('Autre processus associé à Borderlands 2 détecté. Exécutable du jeu non reconnu.');
                    else if (result.game_session)
                        report.subtitle += '\n' + _('Processus associé au jeu, exécutable non détecté.');
                    else if (result.borderlands_running === false && result.borderlands_shortcut)
                        report.subtitle += '\n' + _('Aucun processus de Borderlands 2 reconnu.');
                    if (result.game_recent_add)
                        report.subtitle += '\n' + _('Steam a commencé à suivre au moins un processus du jeu dans les cinq dernières minutes.');
                    if (result.game_recent_exit)
                        report.subtitle += '\n' + _('Steam a cessé de suivre au moins un processus du jeu dans les cinq dernières minutes.');
                    if (result.steam_running)
                        report.subtitle += '\n' + _('Steam est déjà ouvert sur le poste distant.');
                    report.subtitle += '\n' + (result.remote_video ? _('Waypipe vidéo disponible sur le pair') :
                        _('Vidéo indisponible sur le pair'));
                    report.subtitle += '\n' + (result.remote_mangohud ? _('MangoHud disponible') :
                        _('MangoHud absent sur le pair'));
                }
            } catch (error) {
                report.title = _('Vérification impossible');
                report.subtitle = explain(error);
            } finally {
                buttons.forEach(row => row.sensitive = true);
            }
        }, _('Vérifier les deux clés et les outils sans lancer de fenêtre')));
    }
    section.add(report);
    buttons.push(action({add: row => advanced.add_row(row)}, _('Vérifier sur ce poste'), 'computer-symbolic',
        () => test(false), _('Sans connexion à l’hôte')));
    const technical = new Adw.ActionRow({title: _('Détails de la connexion'), use_markup: false, visible: false});
    advanced.add_row(technical);
    section.add(advanced);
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
    let generation;
    return async () => {
        const request = generation = {};
        rows.splice(0).forEach(row => section.remove(row));
        try {
            const data = await command(['identity']);
            if (generation !== request)
                return;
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
            if (generation === request)
                show(_('Identité locale indisponible'));
        }
    };
}

function runtimeSummary(runtime) {
    if (runtime?.status === 'version_mismatch' || runtime?.status === 'legacy')
        return _('Mettez à jour le compagnon et rouvrez la session GNOME.');
    if (runtime?.status === 'tiling_conflict')
        return _('O-Tiling et le placement Waypipe ne sont pas synchronisés. Rouvrez la session GNOME.');
    if (runtime?.status !== 'ok')
        return _('État de l’extension indisponible');
    return runtime.version + ' · ' + (runtime.delegated ?
        _('Placement et taille gérés par O-Tiling') : _('Ajustement Waypipe actif'));
}

export function machines(window) {
    const page = new Adw.PreferencesPage({title: _('Ordinateurs'), icon_name: 'computer-symbolic'});
    window.add(page);
    if (!GLib.find_program_in_path("distributed-desktops")) {
        const missing = group(page, _('Compagnon requis'));
        missing.description = _('Installez distributed-desktops sur les deux ordinateurs, puis rouvrez ces réglages. L’extension seule ne peut pas établir de connexion.');
        return;
    }
    const identityPage = new Adw.PreferencesPage({title: _('Mon identité'), icon_name: 'avatar-default-symbolic'});
    window.add(identityPage);
    const refreshIdentity = identitySection(identityPage, window);
    const top = group(page, _('Mes ordinateurs'));
    const cli = new Adw.ActionRow({title: _('Commande locale'), use_markup: false});
    const versions = group(identityPage, _('Version locale'));
    versions.add(cli);
    const shell = new Adw.ActionRow({title: _('Extension chargée dans GNOME'), use_markup: false});
    versions.add(shell);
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
    let generation;
    async function refresh() {
        const request = generation = {};
        create.sensitive = reload.sensitive = false;
        groups.splice(0).forEach(item => page.remove(item));
        top.description = cli.subtitle = _('Chargement…');
        shell.subtitle = _('Chargement…');
        command(['doctor', '--bridge']).catch(() => null).then(result => {
            if (request === generation)
                shell.subtitle = runtimeSummary(result?.runtime);
        });
        const version = localVersion();
        const identity = refreshIdentity();
        try {
            const {hosts} = await command(['profiles']);
            if (request !== generation)
                return;
            const ids = Object.keys(hosts).sort();
            top.description = ids.length ? _('Choisissez un profil à modifier ou à vérifier.') :
                _('Ajoutez votre premier hôte pour accéder à ses applications et bureaux.');
            for (const id of ids) {
                const host = hosts[id];
                const section = group(page, GLib.markup_escape_text(host.name, -1));
                groups.push(section);
                const route = host.wan_enabled ? _('Réseau privé distant') : _('Réseau local');
                action(section, _('Modifier le profil'), 'document-edit-symbolic',
                    () => editor(window, refresh, id, host), id + ' · ' + route + ' · ' + host.address);
                action(section, _('Créer une invitation'), 'mail-send-symbolic',
                    () => openPairing(id, host.interface),
                    host.permissions.includes('app.prepare') ? '' : _('Configurer le lancement Waypipe…'));
                checks(section, id, host);
            }
            create.sensitive = true;
        } catch (error) {
            if (request === generation)
                top.description = explain(error);
        } finally {
            const [local] = await Promise.all([version, identity]);
            if (request === generation) {
                cli.subtitle = local;
                reload.sensitive = true;
            }
        }
    }
    refresh();
}
