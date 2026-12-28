import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';
import {gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export function serverTrust(window, page, command) {
    const group = new Adw.PreferencesGroup({
        title: _('Clé du serveur SSH'),
        description: _('Première connexion uniquement. Sur le serveur, copiez sa clé publique. Sur le client, vérifiez séparément son empreinte sur l’écran du serveur.'),
    });
    page.add(group);
    const row = new Adw.ActionRow({title: _('Clé publique de ce serveur'), use_markup: false});
    group.add(row);
    const copy = new Gtk.Button({icon_name: 'edit-copy-symbolic', sensitive: false,
        valign: Gtk.Align.CENTER, tooltip_text: _('Copier la clé publique du serveur')});
    row.add_suffix(copy);
    command(['trust', 'public']).then(data => {
        row.subtitle = data.fingerprint;
        copy.sensitive = true;
        copy.connect('clicked', () => {
            copy.get_clipboard().set(data.key);
            window.add_toast(new Adw.Toast({title: _('Clé publique copiée')}));
        });
    }).catch(() => { row.subtitle = _('Empreinte SSH Ed25519 indisponible'); });
    const fields = {};
    for (const [key, title] of [
        ['host', _('Identifiant du profil local')],
        ['address', _('Adresse IPv4 du serveur')],
        ['key', _('Clé publique du serveur distant')],
        ['fingerprint', _('Empreinte SHA256 vérifiée sur le serveur')],
    ]) {
        fields[key] = new Adw.EntryRow({title});
        group.add(fields[key]);
    }
    const save = new Gtk.Button({label: _('Enregistrer ce serveur dans known_hosts'), halign: Gtk.Align.CENTER});
    group.add(save);
    save.connect('clicked', async () => {
        save.sensitive = false;
        let message;
        try {
            const data = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, v.text.trim()]));
            const result = await command(['trust', 'pin'], data);
            message = result.added ? _('Serveur enregistré') : _('Serveur déjà connu');
        } catch (error) {
            message = ({
                HOST_KEY_CHANGED: _('Conflit avec une clé connue. Vérifiez le serveur.'),
                FINGERPRINT_MISMATCH: _('Empreinte différente. Aucun ajout.'),
                PROFILE_MISMATCH: _('Vérifiez le profil LAN et son adresse.'),
                INVALID_PUBLIC_KEY: _('Clé publique Ed25519 attendue.'),
            })[error.message] ?? _('Enregistrement du serveur refusé');
        } finally {
            save.sensitive = true;
        }
        window.add_toast(new Adw.Toast({title: message}));
    });
}
