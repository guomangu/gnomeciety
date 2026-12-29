import Gio from 'gi://Gio';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

export function gameOptions(menu, settings, Action) {
    const rates = [60, 90, 120];
    const title = fps => _('Jeu · plafond') + ' ' + fps + ' ' + _('i/s');
    const rate = new Action(title(settings.get_uint('game-fps')), () => {
        const index = rates.indexOf(settings.get_uint('game-fps'));
        const next = rates[(index + 1) % rates.length];
        if (settings.set_uint('game-fps', next)) {
            rate.label.text = title(next);
            Main.notify(_('Jeu'), _('Relancez Steam et le jeu pour appliquer le réglage.'));
        }
    });
    menu.addMenuItem(rate);
    const video = new PopupMenu.PopupSwitchMenuItem(_('Jeu · vidéo H.264'), settings.get_boolean('game-video'));
    video.connect('toggled', (_row, enabled) => settings.set_boolean('game-video', enabled));
    menu.addMenuItem(video);
    const pointer = new PopupMenu.PopupSwitchMenuItem(
        _('Borderlands 2 · mode direct · retenir la souris (libérer avec Super + Maj + F11)'),
        settings.get_boolean('game-pointer'));
    pointer.connect('toggled', (_row, enabled) => settings.set_boolean('game-pointer', enabled));
    const signal = settings.connect('changed::game-pointer', () =>
        pointer.setToggleState(settings.get_boolean('game-pointer')));
    pointer.connect('destroy', () => settings.disconnect(signal));
    menu.addMenuItem(pointer);
}

export function measureLink(id, token) {
    const flags = Gio.SubprocessFlags;
    const title = _('Débit du câble');
    try {
        const proc = Gio.Subprocess.new(['distributed-desktops', 'link-stats', id],
            flags.STDOUT_PIPE | flags.STDERR_SILENCE);
        proc.communicate_utf8_async(null, token, (child, result) => {
            if (token.is_cancelled())
                return;
            try {
                const [, output] = child.communicate_utf8_finish(result);
                const data = JSON.parse(output);
                if (!data.ok)
                    throw new Error();
                const rate = data.speed_mbps ? ' · ' + data.peak_percent.toFixed(1) + ' %' : '';
                Main.notify(title, '↓ ' + data.rx_mbps.toFixed(1) + '   ↑ ' +
                    data.tx_mbps.toFixed(1) + ' Mbit/s' + rate);
            } catch {
                Main.notify(title, _('Mesure indisponible. Vérifiez le câble et le profil.'));
            }
        });
    } catch {
        Main.notify(title, _('Mesure indisponible. Vérifiez le câble et le profil.'));
    }
}
