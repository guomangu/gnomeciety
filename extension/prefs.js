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
        const sync = new Adw.SwitchRow({
            title: _('Synchroniser la résolution des jeux compatibles sur ce poste'),
            subtitle: _('Lors du lancement avec un profil de jeu, le compagnon sauvegarde la configuration vidéo avant la première modification.'),
        });
        settings.bind('sync-game-display', sync, 'active', Gio.SettingsBindFlags.DEFAULT);
        local.add(sync);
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
        serverTrust(window, page, command);
    }
}
