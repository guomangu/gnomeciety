import {displays} from './displays.js';
import {serverTrust} from './trust.js';
import {machines, command} from './machines.js';
import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';
import {ExtensionPreferences, gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export default class Preferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        const settings = this.getSettings();
        machines(window);
        displays(window);
        const page = new Adw.PreferencesPage({title: _('Réglages'), icon_name: 'preferences-system-symbolic'});
        window.add(page);
        const local = new Adw.PreferencesGroup({
            title: _('Sur cet ordinateur'),
            description: _('Le compagnon doit aussi autoriser chaque action. Une bascule peut masquer Remmina.'),
        });
        page.add(local);
        for (const [key, title] of [['share', _('Partager la liste des bureaux')],
            ['activate', _('Autoriser le changement de bureau')]]) {
            const row = new Adw.SwitchRow({title});
            local.add(row);
            settings.bind(key, row, 'active', Gio.SettingsBindFlags.DEFAULT);
            if (key === 'activate')
                settings.bind('share', row, 'sensitive', Gio.SettingsBindFlags.GET);
        }
        const remote = new Adw.PreferencesGroup({
            title: _('Sur les hôtes distants'),
            description: _('Indiquez uniquement une source isolée vérifiée sans Remmina visible. Effacez-la si la disposition change.'),
        });
        page.add(remote);
        const source = new Adw.EntryRow({title: _('Identifiant de source vérifiée')});
        remote.add(source);
        settings.bind('source', source, 'text', Gio.SettingsBindFlags.DEFAULT);
        const profiles = ['auto', 'intel', 'nvidia-prime', 'mesa-secondary'];
        const gpu = new Adw.ComboRow({
            title: _('Profil graphique Waypipe'),
            model: Gtk.StringList.new(profiles),
            selected: Math.max(0, profiles.indexOf(settings.get_string('profile'))),
        });
        gpu.connect('notify::selected', () => settings.set_string('profile', profiles[gpu.selected]));
        remote.add(gpu);
        localWindows(page, settings);
        serverTrust(window, page, command);
    }
}

function localWindows(page, settings) {
    const group = new Adw.PreferencesGroup({
        title: _('Fenêtres et jeux sur ce poste'),
        description: _('Actions ponctuelles. Les marges et Smart Gaps restent inchangés.'),
    });
    page.add(group);
    const sync = new Adw.SwitchRow({
        title: _('Synchroniser la résolution de Borderlands 2 sur ce poste'),
        subtitle: _('Pour les profils 720p et 1080p, sauvegarde WillowEngine.ini avant la première modification. À activer sur le PC de jeu.'),
    });
    settings.bind('sync-game-display', sync, 'active', Gio.SettingsBindFlags.DEFAULT);
    group.add(sync);
    const actions = [
        ['fit-codex', _('Ajuster Codex à l’écran virtuel'),
            _('Une seule fenêtre Codex XWayland. Autorise une taille minimale de 580 × 580 jusqu’à sa fermeture.')],
        ['float-game', _('O-Tiling · laisser flotter Borderlands 2'),
            _('Sauvegarde config.json et ajoute deux exceptions. Reconnectez la session pour les charger.')],
        ['exclude-blur', _('Blur my Shell · exclure Borderlands 2'),
            _('Ajoute la classe Steam 49520 et le titre DX9 aux exceptions du flou.')],
    ];
    for (const [action, title, subtitle] of actions) {
        const row = new Adw.ActionRow({title, subtitle});
        const button = new Gtk.Button({label: _('Appliquer'), valign: Gtk.Align.CENTER});
        row.add_suffix(button);
        group.add(row);
        button.connect('clicked', async () => {
            button.sensitive = false;
            try {
                const result = await command(['window-tools', action]);
                const statuses = {
                    present: _('Exceptions déjà présentes.'),
                    changed: action === 'float-game' ? _('Exceptions enregistrées. Reconnectez la session.') :
                        _('Exceptions enregistrées.'),
                    selective: _('Le flou global est désactivé. Aucun changement.'),
                    requested: _('Placement demandé. Vérifiez la fenêtre sur l’écran virtuel.'),
                    ambiguous: _('Gardez une seule fenêtre Codex visible et non maximisée.'),
                    layout: _('Un seul écran virtuel de 1280 × 720 ou plus est nécessaire.'),
                };
                row.subtitle = statuses[result.status] ?? _('Action indisponible sur ce poste');
            } catch {
                row.subtitle = _('Action impossible. Vérifiez le compagnon et la configuration locale.');
            } finally {
                button.sensitive = true;
            }
        });
    }
}
