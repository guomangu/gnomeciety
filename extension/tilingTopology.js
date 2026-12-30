import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';

const uuid = 'o-tiling@oliwebd.github.com';

// Only the version whose monitor cache and forest contract are exercised by
// the private Shell test. Never load an inactive extension or replace methods.
export class TilingTopology {
    constructor() {
        this.manager = Main.extensionManager;
        this.signal = this.manager.connect('extension-state-changed', (_manager, extension) => {
            if (extension.uuid === uuid)
                this.sync(extension);
        });
        this.sync(this.manager.lookup(uuid));
    }

    async sync(extension) {
        this.module = null;
        const token = this.token = {};
        if (extension?.state !== ExtensionState.ACTIVE || extension.metadata?.version !== 32 ||
            extension.metadata['version-name'] !== '2.13.00')
            return;
        try {
            const module = await import(extension.dir.get_child('extension.js').get_uri());
            if (this.token === token && extension.state === ExtensionState.ACTIVE)
                this.module = module;
        } catch (error) {
            console.warn('Ordinateurs: O-Tiling unavailable', error.message);
        }
    }

    changed(previous, current) {
        const owner = this.module?.ext;
        if (!owner?.auto_tiler || !previous.size || !current.size ||
            ![...previous.keys(), ...current.keys()].some(name => /^Meta-\d+$/.test(name)))
            return false;
        if (previous.size === current.size &&
            Array.from(previous).every(([name, i]) => current.get(name) === i))
            return false;
        try {
            return alignTiling(owner, previous, current, global.display.get_primary_monitor());
        } catch (error) {
            console.warn('Ordinateurs: incompatible O-Tiling topology', error.message);
            return false;
        }
    }

    destroy() {
        this.token = this.module = null;
        this.manager.disconnect(this.signal);
    }
}

// O-Tiling 32 treats a count change as permission to migrate every tree,
// even a tree on an unchanged display. Supply the new geometry before its
// queued event. Its normal same-count path then only recomputes tile sizes.
// Workspace changes of the parked clients are still processed by O-Tiling.
export function alignTiling(owner, previous, current, primary) {
    const forest = owner.auto_tiler.forest;
    if (!(owner.displays?.[1] instanceof Map) || !(forest?.toplevel instanceof Map) ||
        !forest.forks?.values || !owner.monitors?.iter ||
        !Array.from(current.values()).includes(primary))
        return false;
    const displays = new Map();
    const mapping = new Map();
    for (const [name, i] of current) {
        if (i < 0 || displays.has(i))
            return false;
        const ws = owner.monitor_work_area(i);
        const geometry = Main.layoutManager.monitors.find(mon => mon.index === i);
        if (!geometry)
            return false;
        const area = ws.constructor.from_meta(geometry);
        if (!(area?.width > 0 && area.height > 0 && ws?.width > 0 && ws.height > 0))
            return false;
        displays.set(i, {area, ws});
        if (previous.has(name))
            mapping.set(previous.get(name), i);
    }

    // Reindex surviving trees as a single permutation. Leave former residents
    // distinguishable so that their own workspace-changed detaches them.
    const slots = new Set();
    for (const [, slot] of forest.toplevel.values())
        slots.add(slot);
    for (const [, slot] of owner.monitors.iter())
        slots.add(slot);
    const forks = Array.from(forest.forks.values());
    if ([...slots].some(slot => !Array.isArray(slot) || !Number.isInteger(slot[0])))
        return false;
    // workareas-changed can precede our monitors-changed handler. In that
    // order the 2 s migration has already been scheduled for this layout.
    const pending = owner._timeouts?.displays_updating;
    if (pending && owner.displays[1].size === current.size) {
        const source = GLib.MainContext.default().find_source_by_id(pending);
        if (source) {
            source.destroy();
            owner._timeouts.displays_updating = null;
        }
    }
    for (const slot of slots) {
        if (mapping.has(slot[0]))
            slot[0] = mapping.get(slot[0]);
    }
    for (const fork of forks) {
        if (mapping.has(fork.monitor) || !displays.has(fork.monitor)) {
            fork.monitor = mapping.get(fork.monitor) ?? primary;
            fork.on_primary_display = fork.monitor === primary;
        }
    }
    owner.displays = [primary, displays];
    return true;
}
