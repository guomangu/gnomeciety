// Meta.Rectangle coordinates are logical pixels, including on mixed-scale displays.
function validSize(size) {
    return Number.isSafeInteger(size?.width) && size.width > 0 &&
        Number.isSafeInteger(size.height) && size.height > 0;
}

function validRect(rect) {
    return validSize(rect) && Number.isSafeInteger(rect.x) && Number.isSafeInteger(rect.y) &&
        Number.isSafeInteger(rect.x + rect.width) && Number.isSafeInteger(rect.y + rect.height);
}

export function fitFrame(frame, area, preferred = null) {
    if (!validRect(frame) || !validRect(area) || (preferred !== null && !validSize(preferred)))
        return null;

    // Always scale from the user's last size to avoid accumulating rounding errors.
    const size = preferred ?? frame;
    const scale = Math.min(1, area.width / size.width, area.height / size.height);
    const width = Math.max(1, Math.min(area.width, Math.round(size.width * scale)));
    const height = Math.max(1, Math.min(area.height, Math.round(size.height * scale)));
    const x = Math.max(area.x, Math.min(frame.x, area.x + area.width - width));
    const y = Math.max(area.y, Math.min(frame.y, area.y + area.height - height));

    if (x === frame.x && y === frame.y && width === frame.width && height === frame.height)
        return null;
    return {x, y, width, height};
}

// Proton can expose the Steam class as a Wayland app ID through Xwayland
// Satellite. Some clients only expose the renderer in their title.
export function managesOwnFrame(win) {
    // The nested compositor can be windowed briefly during a fullscreen
    // refresh. Never let title-bar recovery race that transition.
    return win.get_title?.()?.startsWith('KDE Wayland Compositor ') ||
        [win.get_wm_class?.(), win.get_gtk_application_id?.()]
        .some(value => /^steam_app_[1-9]\d*$/i.test(value ?? '')) ||
        / \((?:32|64)-bit, DX\d+\)$/i.test(win.get_title?.() ?? '');
}
