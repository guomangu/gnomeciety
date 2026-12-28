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
