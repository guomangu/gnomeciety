// Load the packaged module through GNOME Shell's actual preferences resources.
import Adw from 'gi://Adw?version=1';
import Gtk from 'gi://Gtk?version=4.0';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const root = GLib.get_current_dir() + '/build/usr';
const [, sourceMetadata] = Gio.File.new_for_path('extension/metadata.json').load_contents(null);
const {uuid} = JSON.parse(new TextDecoder().decode(sourceMetadata));
const path = root + '/share/gnome-shell/extensions/' + uuid;
const dir = Gio.File.new_for_path(path);
const temp = GLib.dir_make_tmp('dd-prefs-XXXXXX');
GLib.setenv('GSETTINGS_BACKEND', 'memory', true);
GLib.setenv('XDG_CONFIG_HOME', temp, true);
GLib.setenv('PATH', root + '/bin:/usr/bin:/bin', true);
GLib.setenv('DD_SIMULATE', '1', true);
try {
    Gio.resources_register(Gio.Resource.load('/usr/share/gnome-shell/org.gnome.Shell.Extensions.src.gresource'));
    const {extensionManager} = await import('resource:///org/gnome/Shell/Extensions/js/extensionsService.js');
    const {default: Preferences} = await import(dir.get_child('prefs.js').get_uri());
    const {pairing} = await import(dir.get_child('pairing.js').get_uri());
    if (typeof pairing !== 'function')
        throw new Error('Assistant absent');
    const [, data] = dir.get_child('metadata.json').load_contents(null);
    const metadata = JSON.parse(new TextDecoder().decode(data));
    const extension = extensionManager.createExtensionObject({
        uuid: new GLib.Variant('s', uuid), path: new GLib.Variant('s', path),
    });
    const prefs = extension.stateObj = new Preferences({...metadata, dir, path});
    if (!prefs.getSettings() || !('can_close' in Adw.PreferencesDialog.prototype) ||
        !Adw.PreferencesDialog.prototype.force_close || !Adw.PreferencesWindow.prototype.add_toast)
        throw new Error('API Adwaita manquante');
    print('Module de préférences, schéma et API Adwaita chargés');
    if (!ARGV.includes('--import-only')) {
        if (!Gtk.init_check())
            throw new Error('Session graphique requise');
        Adw.init();
        const window = new Adw.PreferencesWindow();
        prefs.fillPreferencesWindow(window);
        window.present();
        let finish;
        const ready = new Promise(resolve => { finish = resolve; });
        let success = false;
        const deadline = GLib.get_monotonic_time() + 5000000;
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 50, () => {
            const page = window.visible_page;
            const row = page?.get_first_child();
            if (row && containsReadyAction(page))
                success = true;
            if (!success && GLib.get_monotonic_time() < deadline)
                return GLib.SOURCE_CONTINUE;
            finish();
            return GLib.SOURCE_REMOVE;
        });
        await ready;
        window.destroy();
        if (!success)
            throw new Error('Liste indisponible');
        print('Accueil et chargement des profils temporaires vérifiés');
    }
} finally {
    GLib.rmdir(temp);
}

function containsReadyAction(widget) {
    if (widget instanceof Adw.ActionRow && widget.sensitive && widget.activatable &&
        ['Ajouter un ordinateur', 'Add a computer'].includes(widget.title))
        return true;
    for (let child = widget.get_first_child(); child; child = child.get_next_sibling()) {
        if (containsReadyAction(child))
            return true;
    }
    return false;
}
