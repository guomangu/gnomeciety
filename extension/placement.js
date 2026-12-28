// Mutter DisplayConfig. Pure conversion from GetCurrentState to logical_monitors.
function check(condition) {
    if (!condition)
        throw new Error('INVALID_LAYOUT');
}

function unpack(value) {
    return value?.unpack?.() ?? value;
}

function validateGeometry(rects) {
    const edges = rects.map(() => []);
    for (const [i, a] of rects.entries()) {
        for (let j = 0; j < i; j++) {
            const b = rects[j];
            const dx = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
            const dy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
            check(dx <= 0 || dy <= 0);
            // A corner alone cannot carry the pointer across screens.
            if ((dx === 0 && dy > 0) || (dy === 0 && dx > 0)) {
                edges[i].push(j);
                edges[j].push(i);
            }
        }
    }
    const connected = new Set([0]);
    for (const i of connected)
        edges[i].forEach(j => connected.add(j));
    check(connected.size === rects.length);
}

export function plan(state, connector, side) {
    check(Array.isArray(state) && typeof connector === 'string' && /^Meta-\d+$/.test(connector));
    check(['left', 'right', 'top', 'bottom'].includes(side));
    const [, monitors, logical, properties] = state;
    const layout = unpack(properties?.['layout-mode']) ?? 1;
    check((layout === 1 || layout === 2) && Array.isArray(monitors) &&
        Array.isArray(logical) && logical.length >= 2);
    const modes = new Map();
    for (const [[name], list] of monitors) {
        check(typeof name === 'string' && name.length && !modes.has(name));
        check(!/^Meta-\d+$/.test(name) || name === connector);
        modes.set(name, list);
    }
    const used = new Set();
    const rects = logical.map(([x, y, scale, transform, primary, outputs]) => {
        check(Number.isInteger(x) && Number.isInteger(y) && Number.isFinite(scale) && scale > 0 &&
            Number.isInteger(transform) && transform >= 0 && transform <= 7 &&
            typeof primary === 'boolean' && outputs.length === 1);
        const [[name]] = outputs;
        check(modes.has(name) && !used.has(name));
        used.add(name);
        const current = modes.get(name).filter(mode => unpack(mode[6]?.['is-current']) === true);
        check(current.length === 1);
        const [[mode, width, height]] = current;
        check(typeof mode === 'string' && mode.length && Number.isInteger(width) && width > 0 &&
            Number.isInteger(height) && height > 0);
        const divisor = layout === 1 ? scale : 1;
        const w = Math.round((transform % 2 ? height : width) / divisor);
        const h = Math.round((transform % 2 ? width : height) / divisor);
        check(w > 0 && h > 0);
        return {x, y, w, h, scale, transform, primary, name, mode};
    });
    const virtual = rects.find(r => r.name === connector);
    check(virtual && rects.filter(r => r.primary).length === 1);
    const fixed = rects.filter(r => r !== virtual);
    validateGeometry(fixed);

    // Attach to a real edge, even when the physical layout is stepped.
    const extent = r => ({left: -r.x, right: r.x + r.w, top: -r.y, bottom: r.y + r.h})[side];
    const anchor = fixed.reduce((best, r) => extent(r) > extent(best) ||
        (extent(r) === extent(best) && r.primary) ? r : best);
    virtual.x = anchor.x;
    virtual.y = anchor.y;
    switch (side) {
    case 'left': virtual.x -= virtual.w; break;
    case 'right': virtual.x += anchor.w; break;
    case 'top': virtual.y -= virtual.h; break;
    case 'bottom': virtual.y += anchor.h; break;
    }
    validateGeometry(rects);
    const minX = Math.min(...rects.map(r => r.x));
    const minY = Math.min(...rects.map(r => r.y));
    return rects.map(({x, y, w, h, scale, transform, primary, name, mode}) => {
        check(x - minX + w <= 0x7fffffff && y - minY + h <= 0x7fffffff);
        return [x - minX, y - minY, scale, transform, primary, [[name, mode, {}]]];
    });
}
