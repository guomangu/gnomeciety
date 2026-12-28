// One short-lived handoff per approved incoming connection. Never track unrelated
// windows or keep reasserting fullscreen once the user has control.
export class DisplayHandoff {
    constructor(windows, activate) {
        this.windows = windows;
        this.activate = activate;
        this.before = new Map(windows().map(w => [w, [w.get_title(), w.is_fullscreen()]]));
        this.ticks = 0;
    }

    tick(focus, profile) {
        if (++this.ticks > 60)
            return 'timeout';
        const candidates = this.windows().filter(w => {
            const title = w.get_title()?.trim();
            const old = this.before.get(w);
            if (!title || /^(org\.remmina\.)?remmina$/i.test(title) || w.minimized)
                return false;
            if (old && old[0] === title && old[1] === w.is_fullscreen() && w !== focus)
                return false;
            // Reuse an existing tab only when the local profile matches.
            const matches = profile && (title === profile || title.startsWith(profile + ' - ') ||
                title.startsWith(profile + ' — ') || title === 'Remmina - ' + profile ||
                title === 'Remmina — ' + profile);
            return matches || (!old && w.is_fullscreen());
        });
        const win = candidates.length === 1 ? candidates[0] : null;
        if (!win || win !== this.last) {
            this.last = win;
            return 'wait';
        }
        if (this.applied) {
            if (win !== this.applied)
                return 'timeout';
            return win.is_fullscreen() ? 'done' : 'wait';
        }
        this.applied = win;
        this.activate(win);
        if (!win.is_fullscreen())
            win.make_fullscreen();
        return 'wait';
    }
}
