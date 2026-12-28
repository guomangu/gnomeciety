// Only connector names, dimensions and relative positions are persisted.
function valid(ok) {
    if (!ok)
        throw new Error('INVALID_LAYOUT');
}

const integer = n => Number.isInteger(n) && Math.abs(n) <= 0x7fffffff;
const unpack = value => value?.unpack?.() ?? value;
const virtual = name => /^Meta-\d+$/.test(name);

function geometry(rects) {
    const links = rects.map(() => []);
    for (const [i, a] of rects.entries()) {
        for (let j = 0; j < i; j++) {
            const b = rects[j];
            const dx = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
            const dy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
            valid(dx <= 0 || dy <= 0);
            if ((dx === 0 && dy > 0) || (dy === 0 && dx > 0)) {
                links[i].push(j);
                links[j].push(i);
            }
        }
    }
    const seen = new Set([0]);
    for (const i of seen)
        links[i].forEach(j => seen.add(j));
    valid(seen.size === rects.length);
    const x0 = Math.min(...rects.map(r => r.x));
    const y0 = Math.min(...rects.map(r => r.y));
    valid(rects.every(r => integer(r.x - x0 + r.w) && integer(r.y - y0 + r.h)));
    return [x0, y0];
}

function read([, monitors, logical, props]) {
    const layout = unpack(props?.['layout-mode']) ?? 1;
    valid([1, 2].includes(layout) && logical.length >= 2);
    const modes = new Map();
    for (const [[name], list] of monitors) {
        valid(typeof name === 'string' && /^[A-Za-z0-9_.:-]{1,64}$/.test(name) && !modes.has(name));
        modes.set(name, list);
    }
    valid([...modes.keys()].filter(virtual).length === 1);
    const rects = logical.map(([x, y, scale, rotation, primary, outputs]) => {
        valid(integer(x) && integer(y) && Number.isFinite(scale) && scale > 0 &&
            integer(rotation) && rotation >= 0 && rotation <= 7 &&
            typeof primary === 'boolean' && outputs.length === 1);
        const [[name]] = outputs;
        valid(modes.has(name));
        const current = modes.get(name).filter(m => unpack(m[6]?.['is-current']) === true);
        modes.delete(name);
        valid(current.length === 1);
        const [[mode, width, height]] = current;
        valid(typeof mode === 'string' && mode.length && integer(width) && width > 0 &&
            integer(height) && height > 0);
        const divisor = layout === 1 ? scale : 1;
        const w = Math.round((rotation % 2 ? height : width) / divisor);
        const h = Math.round((rotation % 2 ? width : height) / divisor);
        valid(integer(w) && w > 0 && integer(h) && h > 0);
        return {name, mode, x, y, w, h, width, height, scale, rotation, primary};
    });
    const screen = rects.find(r => virtual(r.name));
    valid(screen && rects.filter(r => r.primary).length === 1);
    geometry(rects);
    const fixed = rects.filter(r => r !== screen);
    const [x0, y0] = geometry(fixed);
    const signature = fixed.map(r => [r.name, r.x - x0, r.y - y0, r.width, r.height, r.w, r.h])
        .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0);
    return {rects, screen, x0, y0, signature: [layout, signature,
        screen.width, screen.height, screen.w, screen.h]};
}

export function remember(state) {
    const {signature, screen, x0, y0} = read(state);
    return JSON.stringify({v: 1, signature, x: screen.x - x0, y: screen.y - y0});
}

export function restore(state, saved) {
    valid(typeof saved === 'string' && saved.length <= 16384);
    const memory = JSON.parse(saved);
    valid(memory?.v === 1 && integer(memory.x) && integer(memory.y));
    const {rects, screen, x0, y0, signature} = read(state);
    if (JSON.stringify(memory.signature) !== JSON.stringify(signature))
        throw new Error('INCOMPATIBLE_LAYOUT');
    if (memory.x === screen.x - x0 && memory.y === screen.y - y0)
        return null;
    screen.x = x0 + memory.x;
    screen.y = y0 + memory.y;
    const [left, top] = geometry(rects);
    return rects.map(r => [r.x - left, r.y - top, r.scale, r.rotation,
        r.primary, [[r.name, r.mode, {}]]]);
}
