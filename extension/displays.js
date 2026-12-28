import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';
import {gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export function layout([, monitors, logical, properties]) {
    const physical = properties['layout-mode']?.unpack() === 2;
    return logical.flatMap(([x, y, scale, rotation, primary, outputs]) => {
        const names = outputs.map(([name]) => name);
        const modes = monitors.find(([[name]]) => name === names[0])?.[1];
        const mode = modes?.find(row => row[6]['is-current']?.unpack());
        if (!mode || !scale)
            return [];
        const [, w, h] = mode;
        const divisor = physical ? 1 : scale;
        return [{x, y, primary, names, virtual: names.some(name => /^Meta-\d+$/.test(name)),
            width: Math.round((rotation % 2 ? h : w) / divisor),
            height: Math.round((rotation % 2 ? w : h) / divisor)}];
    });
}

function paint(cr, width, height, outputs) {
    if (!outputs.length)
        return;
    const w = Math.max(...outputs.map(o => o.x + o.width));
    const h = Math.max(...outputs.map(o => o.y + o.height));
    const k = Math.min((width - 20) / w, (height - 20) / h);
    cr.translate((width - w * k) / 2, (height - h * k) / 2);
    for (const o of outputs) {
        cr.save();
        cr.translate(o.x * k, o.y * k);
        const a = o.width * k, b = o.height * k;
        cr.rectangle(1, 1, a - 2, b - 2);
        cr.clip();
        cr.setSourceRGB(...(o.virtual ? [0.02, 0.41, 0.37] : [0.13, 0.3, 0.56]));
        cr.paint();
        cr.setSourceRGB(1, 1, 1);
        cr.setFontSize(Math.min(14, a / 9, b / 3));
        const label = o.names.join(' + ');
        const ext = cr.textExtents(label);
        cr.moveTo((a - ext.width) / 2, (b + ext.height) / 2);
        cr.showText(label);
        cr.restore();
    }
}

export function displays(window) {
    const page = new Adw.PreferencesPage({title: _('Écran étendu'), icon_name: 'video-display-symbolic'});
    window.add(page);
    function section(title, description) {
        const group = new Adw.PreferencesGroup({title, description});
        page.add(group);
        return group;
    }
    function button(group, title, fn) {
        const row = new Adw.ActionRow({title, activatable: true});
        row.add_suffix(new Gtk.Image({icon_name: 'go-next-symbolic'}));
        row.connect('activated', () => {
            try {
                fn();
            } catch {
                window.add_toast(new Adw.Toast({title: _('Action indisponible sur ce poste')}));
            }
        });
        group.add(row);
        return row;
    }
    const open = (...args) => Gio.Subprocess.new(args, Gio.SubprocessFlags.NONE);
    const host = section(_('Sur le Dell'), _('Choisissez le mode étendu puis activez le partage du bureau dans Système → Bureau à distance. Réservez cet accès à votre réseau de confiance.'));
    const schema = Gio.SettingsSchemaSource.get_default()?.lookup('org.gnome.desktop.remote-desktop.rdp', true);
    if (schema?.has_key('screen-share-mode') && schema.has_key('enable')) {
        const settings = new Gio.Settings({settings_schema: schema});
        const mode = button(host, _('Utiliser un écran supplémentaire'), () => {
            if (!settings.set_string('screen-share-mode', 'extend'))
                throw new Error();
            update();
        });
        function update() {
            const extend = settings.get_string('screen-share-mode') === 'extend';
            mode.sensitive = !extend && settings.is_writable('screen-share-mode');
            mode.subtitle = (extend ? _('Mode étendu') : _('Mode miroir')) + ' · ' +
                (settings.get_boolean('enable') ? _('Partage activé') : _('Partage désactivé'));
        }
        settings.connect('changed', update);
        update();
    }
    button(host, _('Ouvrir les paramètres système'), () => open('gnome-control-center', 'system'));
    const client = section(_('Sur l’Acer'), _('Connectez Remmina au Dell en RDP plein écran. Reconnectez le profil après un changement de mode.'));
    button(client, _('Ouvrir Remmina'), () => open('remmina'));
    const group = section(_('Disposition locale'), _('Sur le Dell, faites glisser l’écran virtuel dans Écrans puis confirmez. Le vert signale un écran virtuel possible, sans identifier son client.'));
    const preview = new Gtk.DrawingArea({content_height: 168, visible: false});
    group.add(preview);
    let outputs = [];
    preview.set_draw_func((_area, cr, w, h) => paint(cr, w, h, outputs));
    const status = button(group, _('Positionner les écrans…'), () => open('gnome-control-center', 'display'));
    const bus = Gio.DBus.session;
    const name = 'org.gnome.Mutter.DisplayConfig';
    const path = '/org/gnome/Mutter/DisplayConfig';
    let signal = 0, request = null;
    function refresh() {
        request?.cancel();
        const token = request = new Gio.Cancellable();
        bus.call(name, path, name, 'GetCurrentState', null, null, Gio.DBusCallFlags.NONE,
            3000, token, (connection, result) => {
                if (token.is_cancelled())
                    return;
                try {
                    outputs = layout(connection.call_finish(result).deepUnpack());
                    status.subtitle = outputs.some(o => o.virtual && o.names.length === 1)
                        ? _('Écran virtuel détecté') : _('En attente d’un écran virtuel indépendant');
                } catch {
                    outputs = [];
                    status.subtitle = _('Disposition indisponible');
                }
                preview.visible = outputs.length > 0;
                preview.queue_draw();
            });
    }
    page.connect('map', () => {
        signal = bus.signal_subscribe(name, name, 'MonitorsChanged', path, null,
            Gio.DBusSignalFlags.NONE, refresh);
        refresh();
    });
    page.connect('unmap', () => {
        request?.cancel();
        if (signal)
            bus.signal_unsubscribe(signal);
        signal = 0;
    });
}
