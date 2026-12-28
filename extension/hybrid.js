// Explicit user attribution only. Never infer a remote process from a window title.
export class HybridWindows {
    links = new Map();

    prune(windows, hosts) {
        for (const [window, host] of this.links) {
            if (!windows.includes(window) || !hosts.includes(host))
                this.links.delete(window);
        }
    }

    assign(host, window, windows) {
        if (!windows.includes(window) || this.links.has(window))
            return false;
        this.links.set(window, host);
        return true;
    }

    move(host, window, windows, target, spaces) {
        if (!windows.includes(window) || this.links.get(window) !== host ||
            !spaces.includes(target) || window.is_on_all_workspaces())
            return false;
        window.change_workspace(target);
        return true;
    }
}
