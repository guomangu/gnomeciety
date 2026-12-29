// Snapshot only in memory. Never persist connector identities or a trial layout.
import {remember} from './layoutMemory.js';

function rowsFor(state) {
    // Reuse validation for connected geometry, single virtual output, no mirrors,
    // a unique primary and exactly one current mode per enabled connector.
    remember(state);
    return state[2].map(([x, y, scale, rotation, primary, [[name]]]) => {
        const modes = state[1].find(([[id]]) => name === id)[1];
        const mode = modes.find(row => row[6]['is-current']?.unpack())[0];
        return [x, y, scale, rotation, primary, [[name, mode, {}]]];
    });
}

function signature(state) {
    const physical = state[1].map(([spec, , props]) => props['is-builtin']?.unpack()
        ? [spec, true] : [spec, false, props['color-mode']?.unpack(), props.underscanning?.unpack()]).sort();
    return JSON.stringify([physical, state[3]['layout-mode']?.unpack(), rowsFor(state).sort()]);
}

export function panelTrial(state) {
    if (state?.[2].length !== 3 || state[1].length !== 3)
        return null;
    try {
        const original = rowsFor(state);
        const panels = state[1].filter(([, , props]) => props['is-builtin']?.unpack() === true);
        if (panels.length !== 1)
            return null;
        const name = panels[0][0][0];
        const primary = original.find(row => row[4]);
        const external = primary[5][0][0];
        if (external === name || /^Meta-/.test(external) || /^Meta-/.test(name) ||
            state[1].find(([[id]]) => id === external)[2]['is-builtin']?.unpack() !== false)
            return null;
        const rows = state[2].filter(row => row[5][0][0] !== name);
        if (rows.some(row => row[2] !== primary[2]) ||
            original.every(row => row[2] === primary[2]))
            return null;
        // Preserve relative offsets. Refuse if the panel was the only bridge.
        const left = Math.min(...rows.map(row => row[0]));
        const top = Math.min(...rows.map(row => row[1]));
        const reduced = [state[0], state[1],
            rows.map(([x, y, ...rest]) => [x - left, y - top, ...rest]), state[3]];
        const expected = signature(reduced);
        // The panel's mode properties may disappear while it is inactive.
        const options = original.find(row => row[5][0][0] === name)[5][0][2];
        for (const key of ['color-mode', 'underscanning']) {
            if (panels[0][2][key])
                options[key] = panels[0][2][key];
        }
        return {original, temporary: rowsFor(reduced), matches: live => {
            try {
                return signature(live) === expected;
            } catch {
                return false;
            }
        }};
    } catch {
        return null;
    }
}
