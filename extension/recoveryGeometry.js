// All rectangles are in Mutter logical coordinates, regardless of display scale.
function valid(rect) {
    return Number.isSafeInteger(rect?.x) && Number.isSafeInteger(rect.y) &&
        Number.isSafeInteger(rect.width) && Number.isSafeInteger(rect.height) &&
        rect.width > 0 && rect.height > 0 &&
        Number.isSafeInteger(rect.x + rect.width) && Number.isSafeInteger(rect.y + rect.height) &&
        Number.isSafeInteger(rect.width * rect.height);
}

function overlap(a, b) {
    const width = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x);
    const height = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y);
    return Math.max(0, width) * Math.max(0, height);
}

// Reserve modest client-side shadows and resize handles. A large difference
// may be an unacknowledged resize rather than a decoration. Never treat it as
// a reason to crop the client or repeatedly shrink its frame.
function margin(value) {
    return value > 0 && value <= 64 ? value : 0;
}

export function recoveryGeometry(frame, monitors, preferredIndex = null, buffer = null, fallbackIndex = null) {
    if (!valid(frame) || !Array.isArray(monitors) ||
        monitors.some(m => !valid(m) || !Number.isSafeInteger(m.index) || m.index < 0))
        return null;

    // Prefer an explicit transfer while the frame still overlaps its destination.
    // If a monitor disappeared, Mutter may have assigned a new monitor before
    // moving the frame there. Only use that fallback when nothing is visible.
    const candidates = monitors.map(m => ({monitor: m, size: overlap(frame, m)}));
    const preferred = candidates.find(item => item.monitor.index === preferredIndex);
    const visible = candidates.filter(item => item.size > 0);
    const target = visible.length
        ? (preferred?.size ? preferred : visible.reduce((a, b) => b.size > a.size ? b : a))
        : (preferred ?? candidates.find(item => item.monitor.index === fallbackIndex));
    if (!target)
        return null;
    const {area, index} = target.monitor;
    if (!valid(area) || overlap(area, target.monitor) !== area.width * area.height)
        return null;

    let {x: left, y: top, width, height} = area;
    if (valid(buffer) && overlap(frame, buffer) === frame.width * frame.height) {
        const dx = margin(frame.x - buffer.x);
        const dy = margin(frame.y - buffer.y);
        const right = margin(buffer.x + buffer.width - frame.x - frame.width);
        const bottom = margin(buffer.y + buffer.height - frame.y - frame.height);
        if (width > dx + right && height > dy + bottom) {
            left += dx;
            top += dy;
            width -= dx + right;
            height -= dy + bottom;
        }
    }
    const w = Math.min(width, frame.width);
    const h = Math.min(height, frame.height);
    const x = Math.max(left, Math.min(frame.x, left + width - w));
    const y = Math.max(top, Math.min(frame.y, top + height - h));
    if (x === frame.x && y === frame.y && w === frame.width && h === frame.height)
        return null;
    return {index, x, y, width: w, height: h};
}
