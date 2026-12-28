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

// A single read per authorized LAN host. The coordinator never sends actions.
export class WorkspaceImports {
    entries = new Map();

    constructor(read, publish, clock, schedule, cancel) {
        Object.assign(this, {read, publish, clock, schedule, cancel});
    }

    sync(hosts, force = false) {
        const eligible = new Map(hosts.filter(([, , , rights]) =>
            rights.includes('workspaces.list') && rights.includes('route:lan') &&
            rights.filter(item => item.startsWith('route:')).length === 1)
            .map(([id, name, , rights]) => [id, {name, activate: rights.includes('workspace.activate')}]));
        for (const [id, entry] of this.entries) {
            const next = eligible.get(id);
            if (!next || next.name !== entry.name || next.activate !== entry.activate)
                this.remove(id);
        }
        for (const [id, info] of eligible) {
            if (!this.entries.has(id))
                this.entries.set(id, {...info, id, failures: 0, timer: 0});
            const entry = this.entries.get(id);
            if (force || (!entry.timer && (!entry.last || this.clock() - entry.last >= 5000))) {
                if (!entry.loading && (force || entry.error))
                    entry.failures = 0;
                this.fetch(entry);
            }
        }
        this.publish();
    }

    remove(id) {
        const entry = this.entries.get(id);
        if (entry?.timer)
            this.cancel(entry.timer);
        this.entries.delete(id);
    }

    stop() {
        for (const id of this.entries.keys())
            this.remove(id);
    }

    fetch(entry) {
        if (entry.loading || this.entries.get(entry.id) !== entry)
            return;
        if (entry.timer)
            this.cancel(entry.timer);
        entry.timer = 0;
        entry.loading = true;
        const complete = (data, error) => {
            if (this.entries.get(entry.id) !== entry)
                return;
            entry.loading = false;
            entry.last = this.clock();
            entry.data = data;
            entry.error = error;
            if (data) {
                entry.failures = 0;
            } else if (['HOST_OFFLINE', 'SSH_REFUSED', 'SESSION_LOCKED', 'SHELL_UNAVAILABLE',
                'BRIDGE_UNAVAILABLE', 'BRIDGE_TIMEOUT', 'SESSION_BUS_UNAVAILABLE',
                'ROUTE_MISMATCH', 'UNKNOWN_OUTCOME', 'BUSY'].includes(error)) {
                if (!entry.failures)
                    entry.since = entry.last;
                const delay = Math.min(30, 2 ** entry.failures++) * 1000;
                if (entry.last + delay - entry.since <= 300000) {
                    entry.timer = this.schedule(delay, () => {
                        entry.timer = 0;
                        this.fetch(entry);
                    });
                }
            }
            this.publish();
        };
        this.read(entry.id, (session, revision, cards) => complete({session, revision, cards}, null),
            error => complete(null, error));
    }
}
