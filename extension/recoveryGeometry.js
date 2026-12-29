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

export function recoveryGeometry(frame, monitors, preferredIndex = null) {
    if (!valid(frame) || !Array.isArray(monitors) ||
        monitors.some(m => !valid(m) || !Number.isSafeInteger(m.index) || m.index < 0))
        return null;

    const touched = monitors.map(m => ({monitor: m, size: overlap(frame, m)}))
        .filter(item => item.size > 0);
    if (!touched.some(item => item.monitor.virtual))
        return null;

    // Probe both button positions. Count both sides of a seam, so a window
    // deliberately spanning adjacent screens stays where the user put it.
    const width = Math.min(36, frame.width);
    const height = Math.min(32, frame.height);
    const hidden = x => {
        const button = {x, y: frame.y, width, height};
        const visible = touched.reduce((sum, item) => sum + overlap(button, item.monitor), 0);
        return visible * 2 < width * height;
    };
    const preferred = touched.find(item => item.monitor.index === preferredIndex);
    // Only a confirmed transfer to a virtual output opts into full fitting.
    // A visible span across a seam is deliberate, even after a transfer.
    const fitDrop = preferred?.monitor.virtual && touched.length === 1;
    if (!fitDrop && !hidden(frame.x) && !hidden(frame.x + frame.width - width))
        return null;

    const target = preferred ?? touched.reduce((a, b) => b.size > a.size ? b : a);
    const {area, index} = target.monitor;
    if (!valid(area) || overlap(area, target.monitor) !== area.width * area.height)
        return null;

    const w = Math.min(area.width, frame.width);
    const h = Math.min(area.height, frame.height);
    const x = Math.max(area.x, Math.min(frame.x, area.x + area.width - w));
    const y = Math.max(area.y, Math.min(frame.y, area.y + area.height - h));
    if (x === frame.x && y === frame.y && w === frame.width && h === frame.height)
        return null;
    return {index, x, y, width: w, height: h};
}
