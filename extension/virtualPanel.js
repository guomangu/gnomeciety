import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';

const uuid = 'dash-to-panel@jderose9.github.com';
const key = 'panel-positions';

// Match Dash to Panel 74's DisplayConfig order and duplicate serial handling.
// Never persist a numerical index that can later refer to a physical display.
export function panelIds(logical) {
    const seen = new Set();
    return logical.map((row, index) => {
        const [name, vendor, , serial] = row[5][0];
        let id = vendor && serial ? vendor + '-' + serial : index;
        if (seen.has(id))
            id = name && !seen.has(name) ? name : index;
        seen.add(id);
        return {id, index, primary: row[4], virtual: row[5].length === 1 && /^Meta-\d+$/.test(name)};
    });
}

export function reconcilePanels(settings, logical, owned) {
    const positions = JSON.parse(settings.get_string(key));
    if (!positions || typeof positions !== 'object' || Array.isArray(positions))
        return owned;
    const rows = panelIds(logical);
    const primary = rows.find(row => row.primary);
    const fallback = settings.get_string('panel-position');
    const next = new Set();
    let changed = false;
    for (const id of owned) {
        if (positions[id] !== 'TOP')
            continue;
        if (rows.some(row => row.id === id && row.virtual)) {
            next.add(id);
        } else {
            delete positions[id];
            changed = true;
        }
    }
    if (primary && !primary.virtual && fallback !== 'TOP' &&
        (positions[primary.id] ?? positions[primary.index]) === 'TOP') {
        for (const {virtual, id, index} of rows) {
            if (!virtual || typeof id !== 'string' || id in positions || index in positions)
                continue;
            positions[id] = 'TOP';
            next.add(id);
            changed = true;
        }
    }
    if (changed && (!settings.is_writable(key) || !settings.set_string(key, JSON.stringify(positions))))
        return owned;
    return next;
}

export class VirtualPanel {
    owned = new Set();

    constructor() {
        this.signal = Main.extensionManager.connect('extension-state-changed', (_manager, ext) => {
            if (ext.uuid === uuid)
                this.update(this.logical ?? []);
        });
    }

    async update(logical) {
        this.logical = logical;
        const token = this.token = {};
        const ext = Main.extensionManager.lookup(uuid);
        try {
            if (ext?.metadata?.version !== 74 || ext.state !== ExtensionState.ACTIVE) {
                this.release();
                return;
            }
            if (!this.owned.size && !panelIds(logical).some(row => row.virtual))
                return;
            const module = await import(ext.dir.get_child('extension.js').get_uri());
            if (this.token !== token || !module.SETTINGS)
                return;
            this.settings = module.SETTINGS;
            this.owned = reconcilePanels(this.settings, logical, this.owned);
        } catch (error) {
            console.warn('Ordinateurs: panel settings unavailable', error.name);
        }
    }

    release() {
        if (this.owned.size)
            this.owned = reconcilePanels(this.settings, [], this.owned);
        this.settings = null;
    }

    destroy() {
        this.token = null;
        Main.extensionManager.disconnect(this.signal);
        try {
            this.release();
        } catch (error) {
            console.warn('Ordinateurs: panel settings unavailable', error.name);
        }
    }
}
