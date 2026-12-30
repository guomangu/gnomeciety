// Source-side ownership: only learn a peer after its request adds one output.
// Never treat a Meta number as a durable identity or infer a host by resolution.
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const validId = value => /^[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}$/.test(value);
const pinOK = value => /^[0-9a-f]{64}$/.test(value);
const sessionOK = value => /^[0-9a-f-]{36}$/.test(value);

// Remmina can close well before the peer's Shell exits during logout.
// Require two positive readings of the old session, separated in time.
const CLOSE_GRACE = 12;
const CLOSE_RECHECK = 30;

export class DisplayResume {
    constructor(link, run) {
        this.link = link;
        this.run = run;
        const {settings, screens} = link.shell;
        this.settings = settings;
        this.records = new Map();
        this.active = new Map();
        this.previous = link.shell.sleepingDisplays;
        link.shell.sleepingDisplays = null;
        this.jobs = new Map();
        this.connectors = null;
        this.pending = null;
        this.destroyed = false;
        this.watch = settings.connect('changed::restore-sessions', () => this.reload());
        screens.peerKey = name => this.active.get(name)?.pin;
        this.reload();
        // The Shell can disable and reload us while a disconnect is under
        // investigation. Never turn that lock cycle into a fresh launch.
        for (const [id, saved] of this.previous?.guards ?? []) {
            const record = this.records.get(id);
            if (record?.pin === saved.pin && record.session === saved.session)
                this.jobs.set(id, saved.job);
        }
        this.observe(screens.connectors);
        this.timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 3, () => {
            this.tick();
            return GLib.SOURCE_CONTINUE;
        });
    }

    reload() {
        this.jobs.clear();
        this.records.clear();
        this.pending = null;
        for (const [id, pin, session] of this.settings.get_value('restore-displays').deepUnpack().slice(0, 64)) {
            if (validId(id) && pinOK(pin) && sessionOK(session))
                this.records.set(id, {id, pin, session});
        }
        this.link.draw();
    }

    enabled() {
        return !this.destroyed && this.settings.get_boolean('restore-sessions');
    }

    save() {
        const rows = Array.from(this.records.values(), r => [r.id, r.pin, r.session]);
        this.settings.set_value('restore-displays', new GLib.Variant('a(sss)', rows));
        this.link.draw();
    }

    forget(id) {
        this.records.delete(id);
        this.jobs.delete(id);
        if (this.pending?.record.id === id)
            this.pending = null;
        this.save();
    }

    canAdd(id) {
        return this.connectors !== null && !this.pending &&
            this.connectors.every(name => this.active.has(name)) &&
            !Array.from(this.active.values()).some(r => r.id === id);
    }

    observe(names) {
        if (!Array.isArray(names) || this.destroyed)
            return;
        if (this.previous) {
            // Lock/unlock can unload the extension without replacing Mutter.
            // Reuse ownership only for an unchanged DisplayConfig serial.
            if (this.previous.serial === this.link.shell.screens.serial)
                this.active = this.previous.active;
            this.previous = null;
        }
        this.connectors = names;
        for (const [name, record] of this.active) {
            if (!names.includes(name)) {
                this.active.delete(name);
                if (this.records.has(record.id))
                    this.jobs.set(record.id, {due: this.now() + CLOSE_GRACE, checkClose: true});
            }
        }
        this.confirm();
    }

    confirm() {
        if (!this.pending || !this.connectors)
            return;
        const {record, before} = this.pending;
        const added = this.connectors.filter(n => !before.includes(n));
        if (added.length !== 1 || before.some(n => !this.connectors.includes(n)))
            return;
        this.active.set(added[0], record);
        this.pending = null;
        this.jobs.delete(record.id);
        if (this.enabled()) {
            this.records.set(record.id, record);
            this.save();
        }
        this.link.shell.screens.observe();
    }

    requested(id, reply, before) {
        if (!this.enabled() || !before || !pinOK(reply.pin) || !sessionOK(reply.session) ||
            !['WAITING', 'START_REQUESTED'].includes(reply.state))
            return;
        const record = {id, pin: reply.pin, session: reply.session};
        this.pending = {record, before, until: this.now() + (reply.state === 'WAITING' ? 150 : 30)};
        this.confirm();
    }

    now() {
        return GLib.get_monotonic_time() / 1000000;
    }

    ready() {
        const {shell} = this.link;
        return this.enabled() && !shell.cancel.is_cancelled() &&
            !Main.screenShield?.locked && !Main.screenShield?.active &&
            Main.screenShield?._loginSession?.Active !== false &&
            Main.sessionMode.currentMode === 'user' && !Main.sessionMode.isLocked &&
            shell.screens.virtual !== null && shell.screens.rdp?.get_boolean('enable') &&
            shell.screens.rdp.get_string('screen-share-mode') === 'extend' &&
            !this.link.busy && !this.pending;
    }

    tick() {
        if (this.pending && this.now() > this.pending.until) {
            // No verified output: never stack repeated Remmina launches.
            const {record} = this.pending;
            this.pending = null;
            this.jobs.set(record.id, {due: this.now() + 60, attempted: record.session});
            this.link.draw();
        }
        if (!this.ready()) {
            if (this.enabled() && this.records.size && this.link.shell.screens.virtual === null &&
                !Main.sessionMode.isLocked)
                this.link.shell.screens.retryUnknown();
            return;
        }
        let running = Array.from(this.jobs.values()).filter(j => j.running).length;
        for (const record of this.records.values()) {
            const {id} = record;
            if (running >= 3)
                break;
            const job = this.jobs.get(id) ?? {due: 0};
            if (job.running || job.due > this.now() || !this.canAdd(id) ||
                !this.link.targets.some(row => row[0] === id))
                continue;
            this.jobs.set(id, job);
            job.running = true;
            running++;
            this.probe(record, job).finally(() => { job.running = false; });
        }
    }

    async probe(record, job) {
        const {id, pin} = record;
        const current = () => !this.destroyed && this.jobs.get(id) === job &&
            this.records.get(id) === record;
        try {
            const reply = await this.run(['display-probe', id, pin], this.link.shell.cancel);
            if (!current() || !this.ready() || !this.canAdd(id))
                return;
            if (reply.pin !== pin || !sessionOK(reply.session))
                return this.forget(id);
            if (job.checkClose && record.session === reply.session) {
                if (job.confirmClose)
                    return this.forget(id);
                job.confirmClose = true;
                job.due = this.now() + CLOSE_RECHECK;
                return;
            }
            if (job.attempted === reply.session) {
                job.due = this.now() + 60;
                return;
            }
            job.checkClose = false;
            job.due = this.now() + 12;
            try {
                await this.link.connect(id, record);
            } catch (error) {
                if (error.message === 'UNKNOWN_OUTCOME')
                    job.attempted = reply.session;
                throw error;
            }
        } catch (error) {
            if (!current())
                return;
            if (['IDENTITY_CHANGED', 'HOST_KEY_CHANGED', 'DENIED', 'UNKNOWN_HOST'].includes(error.message))
                return this.forget(id);
            // Failure proves neither a reboot nor a voluntary close. Recheck
            // the old session from scratch, even after a network interruption.
            job.confirmClose = false;
            job.delay = Math.min(60, (job.delay || 2) * 2);
            job.due = this.now() + job.delay;
        }
    }

    destroy() {
        if (this.link.shell.lockPause) {
            const guards = new Map();
            for (const [id, record] of this.records) {
                const job = this.jobs.get(id);
                const pending = this.pending?.record;
                const attempted = pending?.id === id ? pending.session : job?.attempted;
                if (job?.checkClose || attempted) {
                    guards.set(id, {...record, job: {due: job?.due ?? 0,
                        checkClose: job?.checkClose, attempted}});
                }
            }
            const serial = this.link.shell.screens.serial;
            this.link.shell.sleepingDisplays = {serial, guards,
                active: serial === undefined ? new Map() : this.active};
        }
        this.destroyed = true;
        this.settings.disconnect(this.watch);
        GLib.Source.remove(this.timer);
        this.jobs.clear();
    }
}
