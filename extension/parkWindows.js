// Operate on the former residents of ONE disconnected output. Never infer
// ownership from the primary monitor after Mutter has moved the windows.
function ordinary(win, normal) {
    return win.get_window_type() === normal && !win.get_transient_for() &&
        !win.is_override_redirect() && !win.is_skip_taskbar() &&
        !win.is_always_on_all_workspaces() && win.get_workspace() !== null;
}

function prepare(win, {primary, onlyPrimary, normal}) {
    if (!ordinary(win, normal))
        return false;
    const monitor = win.get_monitor();
    if (monitor < 0)
        return false;
    if (monitor !== primary) {
        if (!onlyPrimary && win.is_on_all_workspaces())
            return false;
        win.move_to_monitor(primary);
        if (win.get_monitor() !== primary)
            return false;
    }
    // On secondary outputs Mutter may force stickiness. Once on primary
    // a remaining pin is intentional. change_workspace() would remove it.
    return !win.is_on_all_workspaces();
}

export function parkWindows(windows, context) {
    const {manager, primary, normal, timestamp, keepAlive} = context;
    if (!Number.isInteger(primary) || primary < 0)
        return null;
    const candidates = [];
    for (const win of new Set(windows)) {
        try {
            if (prepare(win, context))
                candidates.push(win);
        } catch {
            // The window may have been unmanaged during the monitor change.
        }
    }
    if (!candidates.length)
        return null;

    // Use the workspace object throughout. With dynamic workspaces GNOME
    // can replace its trailing empty workspace and renumber the others.
    const target = manager.append_new_workspace(false, timestamp);
    if (!target)
        return null;
    let moved = false;
    for (const win of candidates) {
        try {
            if (!ordinary(win, normal) || win.is_on_all_workspaces() ||
                win.get_monitor() !== primary)
                continue;
            // Mutter moves transient children with their parent. Acting on
            // a dialog separately could pull an unrelated ancestor along.
            win.change_workspace(target);
            if (win.get_workspace() === target)
                moved = true;
        } catch {
            // A failed move must not prevent other windows from being parked.
        }
    }
    if (!moved) {
        // In static mode even an empty appended workspace would persist.
        // Never relocate another window or remove a newly activated workspace.
        if (manager.get_active_workspace() !== target &&
            target.list_windows().every(win => win.is_on_all_workspaces()))
            manager.remove_workspace(target, timestamp);
        return null;
    }
    keepAlive?.(target, 3000);
    return target;
}
