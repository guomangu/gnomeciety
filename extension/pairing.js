import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';
import {gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export function validAlias(text) {
    return /^[A-Za-z0-9_][A-Za-z0-9_-]{0,47}$/.test(text);
}

export function verifyInvitation(info, source, control, waypipe, allowShell) {
    return Boolean(source && control && source === info.source && control === info.control_fingerprint &&
        (info.waypipe_fingerprint
            ? allowShell === true && waypipe === info.waypipe_fingerprint
            : !waypipe && !allowShell));
}

export function uniqueSource(identity, device) {
    if (!device || !Array.isArray(identity?.addresses))
        return '';
    const addresses = new Set(identity.addresses
        .filter(item => item.interface === device && item.address)
        .map(item => item.address));
    return addresses.size === 1 ? [...addresses][0] : '';
}

export function pairing(window, refresh, command, host = null, device = null, explain = null) {
    const dialog = new Adw.PreferencesDialog({
        title: host ? _('Créer une invitation') : _('Invitations et accès entrants'),
        content_width: 610, content_height: 690, search_enabled: false,
    });
    const page = new Adw.PreferencesPage();
    dialog.add(page);
    const toast = title => dialog.add_toast(new Adw.Toast({title}));
    const call = (action, body) => command(['pair', action], body);
    const warning = _('Waypipe donne un accès shell complet à ce compte. Les droits du compagnon ne le limitent pas.');
    function group(title, description = '') {
        const section = new Adw.PreferencesGroup({title, description});
        page.add(section);
        return section;
    }
    function row(section, Type, title, props = {}) {
        const item = new Type({title, ...props});
        section.add(item);
        return item;
    }
    function entry(section, title) {
        return row(section, Adw.EntryRow, title);
    }
    function show(section, title, value) {
        const item = row(section, Adw.ActionRow, title, {subtitle: value, use_markup: false});
        const copy = new Gtk.Button({icon_name: 'edit-copy-symbolic', tooltip_text: _('Copier'),
            css_classes: ['flat'], valign: Gtk.Align.CENTER});
        copy.connect('clicked', () => {
            copy.get_clipboard().set(value);
            toast(_('Copié'));
        });
        item.add_suffix(copy);
        item.activatable_widget = copy;
    }
    async function busy(task) {
        page.sensitive = dialog.can_close = false;
        try {
            await task();
        } catch (error) {
            toast(explain ? explain(error) : _('Assistant indisponible'));
        } finally {
            page.sensitive = dialog.can_close = true;
        }
    }
    function button(section, label, task, style = 'suggested-action') {
        const button = new Gtk.Button({label, css_classes: [style]});
        section.add(button);
        button.connect('clicked', () => busy(task));
    }
    async function save(action, body) {
        if (body.permissions?.includes('workspace.activate') && !body.permissions.includes('workspaces.list'))
            return toast(_('Autorisez aussi la liste des bureaux pour permettre les changements.'));
        const result = await call(action, body);
        if (!result.saved)
            throw new Error('PAIR_FAILED');
        dialog.force_close();
        window.add_toast(new Adw.Toast({title: _('Accès mis à jour')}));
        refresh();
    }
    function permissions(section, existing, apps, accepting = false) {
        const values = new Set(existing);
        for (const [key, title] of [
            ['catalog.list', _('Consulter le catalogue')],
            ['workspaces.list', _('Lister les bureaux')],
            ['workspace.activate', _('Changer de bureau')],
            ['app.prepare', _('Lancer des applications')],
        ]) {
            if (key === 'app.prepare' && accepting) {
                if (apps)
                    values.add(key);
                else
                    values.delete(key);
                continue;
            }
            if (key === 'app.prepare' && !apps && !values.has(key))
                continue;
            const item = row(section, Adw.SwitchRow, title, {active: values.has(key), sensitive: !accepting || !values.has(key)});
            item.connect('notify::active', () => {
                if (item.active)
                    values.add(key);
                else
                    values.delete(key);
            });
        }
        return () => [...values];
    }

    function invite() {
        const section = group(_('Depuis cet ordinateur'),
            _('Indiquez son adresse privée sur la liaison choisie. Les clés existantes seront réutilisées. Toute nouvelle clé de contrôle ou Waypipe sera créée sans phrase secrète.'));
        row(section, Adw.ActionRow, _('Destination'), {subtitle: host, use_markup: false});
        const source = entry(section, _('Adresse IPv4 locale de départ'));
        if (device) {
            let edited = false;
            source.connect('changed', () => { edited = true; });
            command(['identity']).then(identity => {
                const address = uniqueSource(identity, device);
                if (address && !edited && !source.text && section.sensitive)
                    source.text = address;
            }).catch(() => {
                // Manual entry remains available on older installations.
            });
        }
        const shell = row(section, Adw.SwitchRow, _('Inclure Waypipe et activer le lancement sortant'),
            {subtitle: warning});
        button(section, _('Préparer les clés et l’invitation'), async () => {
            const address = source.text.trim();
            if (!address)
                return toast(_('Saisissez une adresse IPv4 valide.'));
            const info = await call('invite', {host, source: address, waypipe: shell.active});
            section.sensitive = false;
            const result = group(_('Invitation publique'),
                _('Transférez le texte puis communiquez séparément les valeurs de vérification par un canal de confiance.'));
            button(result, _('Envoyer par la connexion déjà autorisée'), async () => {
                const response = await call('send', {host, invitation: info.invitation});
                if (response.queued)
                    toast(_('Invitation déposée pour dix minutes. Ouvrez les accès entrants sur l’autre poste.'));
            });
            button(result, _('Copier l’invitation'), async () => {
                dialog.get_clipboard().set(info.invitation);
                toast(_('Copié'));
            });
            show(result, _('Adresse IPv4 locale de départ'), address);
            show(result, _('Empreinte de contrôle'), info.control_fingerprint);
            if (info.waypipe_fingerprint)
                show(result, _('Empreinte Waypipe'), info.waypipe_fingerprint);
            refresh();
        });
    }

    async function incoming() {
        const existingGroups = [];
        const {peers, pending = []} = await call('list');
        const section = group(_('Importer une invitation'),
            _('Collez uniquement le texte public. Aucune autorisation avant validation.'));
        const alias = entry(section, _('Alias local du poste émetteur'));
        const input = entry(section, _('Invitation publique'));
        async function examine(peer, invitation, token = null) {
            if (!validAlias(peer))
                return toast(_('Alias de 1 à 48 lettres ASCII, chiffres, tirets ou tirets bas, sans tiret initial.'));
            const info = await call('inspect', {invitation});
            section.sensitive = false;
            existingGroups.forEach(item => page.remove(item));
            const verify = group(_('Vérifier l’émetteur'),
                _('Saisissez les valeurs obtenues par un canal indépendant sur le poste émetteur.'));
            const source = entry(verify, _('Adresse IPv4 du poste émetteur'));
            const control = entry(verify, _('Empreinte de contrôle'));
            const waypipe = info.waypipe_fingerprint ? entry(verify, _('Empreinte Waypipe')) : null;
            const shell = waypipe && row(verify, Adw.SwitchRow, _('Autoriser explicitement le shell complet'),
                {subtitle: warning});
            const rights = group(_('Droits accordés'), _('Les droits existants sont conservés. Accepter Waypipe autorise aussi le lancement d’applications.'));
            const selected = permissions(rights, Object.hasOwn(peers, peer) ? peers[peer] : [], !!waypipe, true);
            button(rights, _('Accepter et installer les clés publiques'), async () => {
                const address = source.text.trim();
                const first = control.text.trim();
                const second = waypipe?.text.trim() ?? null;
                const allow = shell?.active ?? false;
                if (!verifyInvitation(info, address, first, second, allow))
                    return toast(_('Vérifiez adresse, empreintes et consentement Waypipe.'));
                await save('accept', {peer, invitation, token, source: address,
                    control_fingerprint: first, waypipe_fingerprint: second,
                    allow_shell: allow, permissions: selected()});
            });
            verify.set_header_suffix(new Gtk.Image({icon_name: 'security-high-symbolic'}));
            source.grab_focus();
        }
        button(section, _('Examiner sans autoriser'), () => examine(alias.text.trim(), input.text.trim()));
        for (const request of pending) {
            const received = group(_('Invitation reçue') + ' · ' + request.peer);
            existingGroups.push(received);
            button(received, _('Examiner sans autoriser'), () =>
                examine(request.peer, request.invitation, request.token));
            button(received, _('Refuser'), () =>
                save('dismiss', {peer: request.peer, token: request.token}), 'destructive-action');
        }
        for (const [peer, grants] of Object.entries(peers)) {
            const rights = group(peer, _('Désactiver le lancement retire la clé Waypipe gérée. Vérifiez séparément les autres accès SSH.'));
            existingGroups.push(rights);
            const selected = permissions(rights, grants, false);
            button(rights, _('Enregistrer les droits'), () => save('rights', {peer, permissions: selected()}));
            const confirm = row(rights, Adw.SwitchRow, _('Confirmer la révocation de ce poste'));
            button(rights, _('Révoquer cet accès'), () => confirm.active
                ? save('revoke', {peer}) : toast(_('Confirmez la révocation avant de continuer.')),
            'destructive-action');
        }
    }
    dialog.present(window);
    if (host)
        invite();
    else
        busy(incoming);
}
