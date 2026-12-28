import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';

const tilerId = 'o-tiling@oliwebd.github.com';

// Shell can temporarily re-enable us while the tiler is still deactivating.
// Do not resize during either transition, even if the preference already changed.
export function watchTiling(manager, update) {
    const sync = extension => {
        const state = extension?.state;
        update(state === ExtensionState.ACTIVATING || state === ExtensionState.ACTIVE ||
            state === ExtensionState.DEACTIVATING);
    };
    const signal = manager.connect('extension-state-changed', (_manager, extension) => {
        if (extension.uuid === tilerId)
            sync(extension);
    });
    try {
        sync(manager.lookup(tilerId));
    } catch (error) {
        manager.disconnect(signal);
        throw error;
    }
    return () => manager.disconnect(signal);
}
