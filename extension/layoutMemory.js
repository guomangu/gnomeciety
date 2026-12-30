import GLib from 'gi://GLib';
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

function read([, monitors, logical, props], multi = false) {
    const layout = unpack(props?.['layout-mode']) ?? 1;
    valid([1, 2].includes(layout) && logical.length >= (multi ? 1 : 2));
    const modes = new Map();
    for (const [[name], list] of monitors) {
        valid(typeof name === 'string' && /^[A-Za-z0-9_.:-]{1,64}$/.test(name) && !modes.has(name));
        modes.set(name, list);
    }
    valid(multi || [...modes.keys()].filter(virtual).length === 1);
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
    valid((multi || screen) && rects.filter(r => r.primary).length === 1);
    geometry(rects);
    if (multi)
        return {layout, rects};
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

// v2 uses the authenticated peer for virtual outputs. Never persist raw EDID,
// virtual connector numbers or Mutter mode handles across sessions.
export function profile(state, peerKey) {
    const {layout, rects} = read(state, true);
    const ids = new Set();
    const displays = rects.map(r => {
        const [spec, modes] = state[1].find(([[name]]) => name === r.name);
        const remote = virtual(r.name);
        const hash = remote ? peerKey?.(r.name) :
            GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, JSON.stringify(spec), -1);
        valid(/^[a-f0-9]{64}$/.test(hash));
        const id = (remote ? 'v' : 'p') + hash;
        valid(!ids.has(id));
        ids.add(id);
        const {x, y, width, height, scale, rotation, primary} = r;
        const hz = modes.find(m => m[0] === r.mode)[3];
        return {id, x, y, width, height, hz, scale, rotation, primary};
    });
    valid(displays.some(d => d.id.startsWith('p')));
    const key = JSON.stringify([layout, [...ids].sort()]);
    return {key, displays, rects, text: JSON.stringify({v: 2, key, displays})};
}

function decode(text) {
    try {
        valid(text.length <= 32768);
        const p = JSON.parse(text);
        valid(p.v === 2 && Array.isArray(p.displays) && p.displays.length <= 64);
        return p;
    } catch {
        return null;
    }
}

export function keep(history, snapshot) {
    return [snapshot.text, ...history.filter(s => {
        const old = decode(s);
        return old && old.key !== snapshot.key;
    })].slice(0, 32);
}

export function planProfile(state, snapshot, history) {
    const {key, displays, rects} = snapshot;
    const layout = JSON.parse(key)[0];
    const options = history.map(decode).filter(Boolean);
    // Prefer the exact topology. A larger one can also work when some hosts
    // are offline. Never disable an unrecognised output.
    const old = options.find(p => p.key === key) ?? options.find(p =>
        p.key?.startsWith?.('[' + layout + ',') && p.displays.length > displays.length &&
        displays.every(d => p.displays.some(s => s?.id === d.id)));
    if (!old)
        return null;
    const selected = displays.map(d => {
        const rows = old.displays.filter(s => s?.id === d.id);
        valid(rows.length === 1);
        return rows[0];
    });
    const partial = old.key !== key;
    const useLivePrimary = partial && !selected.some(s => s.primary);
    const desired = selected.map((s, i) => {
        const {name, mode} = rects[i];
        const {x, y, width, height, hz, scale, rotation} = s;
        valid(integer(x) && integer(y) && integer(rotation) && rotation >= 0 && rotation <= 7 &&
            typeof s.primary === 'boolean' && Number.isFinite(scale) && scale > 0 && Number.isFinite(hz));
        const modes = state[1].find(([[id]]) => id === name)[1].filter(m =>
            m[1] === width && m[2] === height && Math.abs(m[3] - hz) < 0.01 && m[5].includes(scale));
        const match = modes.find(m => m[0] === mode) ?? (modes.length === 1 && modes[0]);
        valid(match);
        const divisor = layout === 1 ? scale : 1;
        const w = Math.round((rotation % 2 ? height : width) / divisor);
        const h = Math.round((rotation % 2 ? width : height) / divisor);
        valid(w > 0 && h > 0);
        return {name, x, y, w, h, scale, rotation, mode: match[0],
            primary: useLivePrimary ? rects[i].primary : s.primary};
    });
    valid(desired.filter(d => d.primary).length === 1);
    let origin;
    try {
        origin = geometry(desired);
    } catch (error) {
        if (!partial)
            throw error;
        // Missing intermediate monitor. Close gaps in saved order.
        const order = [...desired].sort((a, b) => a.x - b.x || a.y - b.y);
        let edge = 0;
        for (const d of order) {
            d.x = edge;
            d.y = 0;
            edge += d.w;
        }
        origin = geometry(desired);
    }
    const rows = desired.map(d => [d.x - origin[0], d.y - origin[1], d.scale, d.rotation,
        d.primary, [[d.name, d.mode, {}]]]);
    return rows.every(([x, y, scale, rotation, primary, [[, mode]]], i) => {
        const r = rects[i];
        return x === r.x && y === r.y && scale === r.scale && rotation === r.rotation &&
            primary === r.primary && mode === r.mode;
    }) ? null : rows;
}
