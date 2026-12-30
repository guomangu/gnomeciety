// Appended to the actual InputShare and DisplayLink modules by test_display_link.py.
// Deterministic GLib timers and subprocess completion. No session bus or devices.
function check(ok, message) {
    if (!ok)
        throw Error(message);
}
const _ = text => text;
const describeError = error => error.message;
let clock = 0, nextId = 0;
const timers = new Map();
const GLib = {
    SOURCE_REMOVE: false, SOURCE_CONTINUE: true, PRIORITY_DEFAULT: 0,
    get_monotonic_time: () => clock * 1000,
    Source: {remove: id => timers.delete(id)},
    timeout_add(_priority, delay, fn) {
        timers.set(++nextId, {due: clock + delay, delay, fn});
        return nextId;
    },
    timeout_add_seconds(priority, seconds, fn) {
        return GLib.timeout_add(priority, seconds * 1000, fn);
    },
};
function advance(ms) {
    const end = clock + ms;
    while (timers.size) {
        const [id, timer] = [...timers].sort((a, b) => a[1].due - b[1].due)[0];
        if (timer.due > end)
            break;
        clock = timer.due;
        if (timer.fn())
            timer.due += timer.delay;
        else
            timers.delete(id);
    }
    clock = end;
}
const Main = {notify() {}, overview: {visible: false},
    sessionMode: {currentMode: 'user', connect() {return 1;}, disconnect() {}}};
const St = {Icon: class {}};
const PopupMenu = {PopupMenuItem: class {
    label = {};
    connect(name, handler) { this[name] = handler; }
}};
const pin = 'a'.repeat(64);
const profile = ['peer', 'left', pin];
const events = [];
let exit, status;
const Gio = {
    Cancellable: class {cancel() {}},
    DataInputStream: class {read_line_async() {}},
    SubprocessFlags: {},
    Subprocess: {new(args) {
        events.push(args[1]);
        if (args[1] === 'input-share') {
            return {
                get_stdout_pipe() {},
                get_stdin_pipe() {return {close() {events.push('eof');}};},
                wait_async(_token, callback) {exit = () => callback(this, {});},
                wait_finish() {events.push('exit'); return true;},
                get_successful: () => true,
            };
        }
        check(args[1] === 'extend-display', 'unexpected subprocess');
        return {
            communicate_utf8_async(_data, _token, cb) {cb(this, {});},
            communicate_utf8_finish: () => [true, JSON.stringify({state: status}), ''],
            get_successful: () => true,
        };
    }},
};
function fixture() {
    check(!timers.size, 'timer leaked');
    events.length = 0;
    const share = new InputShare({addMenuItem() {}}, {add_child() {}});
    share.selected = () => profile;
    share.setVirtual(false);
    advance(2000);
    const link = Object.create(DisplayLink.prototype);
    link.shell = {
        cancel: {is_cancelled: () => false},
        inputShare: share,
        screens: {virtual: false, rdp: {get_boolean: () => true, get_string: () => 'extend'}},
    };
    link.targets = [['peer']];
    link.draw = () => {};
    link.sends = () => false;
    return {share, link};
}

for (const outcome of ['success', 'waiting', 'failure', 'timeout', 'revoked', 'cancel', 'paired', 'locked']) {
    const {share, link} = fixture();
    status = outcome === 'success' ? 'START_REQUESTED' : outcome === 'waiting' ? 'WAITING' : 'BUSY';
    if (outcome === 'paired')
        check(share.receive('peer', pin) === 'STARTING', 'receiver fixture');
    else
        share.start(...profile, true);
    const connect = link.connect('peer');
    check(events.join() === 'input-share,eof', 'RDP requested before EOF');
    check(share.receive('peer', pin) === 'BUSY', 'reception while closing');
    if (outcome === 'timeout')
        advance(8001);
    else
        exit();
    await connect;
    if (outcome === 'timeout') {
        exit();
        check(!events.includes('extend-display'), 'RDP despite timed out exit');
        share.destroy();
        continue;
    }
    check(events.join() === 'input-share,eof,exit,extend-display', 'RDP before exit');
    if (outcome === 'success') {
        share.setVirtual(true);
        advance(180000);
        check(!share.session && share.receive('peer', pin) === 'BUSY', 'restart on virtual output');
        share.setVirtual(false);
        advance(1000);
        share.setVirtual(true);
        advance(3000);
        check(!share.session, 'transient disappearance triggered resume');
        share.setVirtual(false);
    } else if (outcome === 'waiting') {
        advance(149999);
        check(!share.session && share.receive('peer', pin) === 'BUSY', 'resume before permission timeout');
        advance(1);
    } else if (outcome === 'revoked') {
        share.selected = () => ['other', 'left', pin];
    } else if (outcome === 'cancel') {
        share.stop();
    } else if (outcome === 'locked') {
        Main.sessionMode.isLocked = true;
    }
    advance(1999);
    check(!share.session, 'restart before stabilization');
    advance(4000);
    check(Boolean(share.session) === ['success', 'failure', 'waiting'].includes(outcome), 'wrong resume: ' + outcome);
    if (share.session)
        check(share.session.automatic && share.session.pin === pin, 'unverified resume');
    Main.sessionMode.isLocked = false;
    share.destroy();
}
for (const outcome of ['restart', 'removed', 'cancel', 'virtual']) {
    const {share} = fixture();
    share.profiles = () => [profile];
    share.start(...profile, true);
    share.session.ready = true;
    share.restartSender(share.session);
    advance(3000);
    check(!share.session && events.join() === 'input-share,eof', 'restart before exit');
    exit();
    if (outcome === 'removed')
        share.profiles = () => [];
    if (outcome === 'cancel')
        share.stop();
    if (outcome === 'virtual')
        share.setVirtual(true);
    advance(1999);
    check(!share.session, 'manual restart before stabilization');
    advance(5000);
    if (outcome === 'restart') {
        check(share.session?.pin === pin && !share.session.automatic &&
            events.join() === 'input-share,eof,exit,input-share', 'manual restart did not use saved preset');
    } else {
        check(!share.session && events.join() === 'input-share,eof,exit', 'unsafe restart: ' + outcome);
    }
    share.destroy();
}
const {share} = fixture();
share.setVirtual(null);
share.schedule(profile);
advance(5000);
share.setVirtual(true);
advance(5000);
check(!events.length && share.receive('peer', pin) === 'BUSY', 'startup on unknown or virtual display');
share.destroy();

for (const outcome of ['retry', 'cancel', 'removed', 'receiver-busy', 'manual', 'portal']) {
    const {share: local} = fixture();
    local.setVirtual(null);
    let probes = 0;
    local.checkDisplays = () => probes++;
    check(local.receive('peer', pin) === 'REMOTE_BRIDGE' && probes === 1 && !events.length,
        'GNOME startup classified as remote refusal');
    local.setVirtual(false);
    local.start(...profile, outcome !== 'manual');
    function message(line) {
        const state = local.session;
        state.reader = {read_line_async(_p, _t, cb) {
            state.reader = new Gio.DataInputStream();
            cb({read_line_finish_utf8: () => [line]}, {});
        }};
        local.read(state);
    }
    if (outcome === 'portal')
        message('PORTAL');
    message(outcome === 'receiver-busy' ? 'REMOTE_BUSY' : 'BUSY');
    if (outcome === 'cancel')
        local.stopRow.activate();
    if (outcome === 'removed')
        local.selected = () => null;
    advance(2001);
    check(!local.session, 'reused busy supervisor');
    exit();
    advance(2000);
    if (outcome === 'retry') {
        check(local.session?.automatic && local.session.pin === pin, 'local busy lost startup');
        message('BUSY');
        exit();
        advance(3999);
        check(!local.session, 'retry without backoff');
        advance(1);
        check(local.session?.automatic, 'retry not scheduled');
    } else {
        check(!local.session && !local.pendingStartup(), 'unexpected retry ' + outcome);
    }
    local.destroy();
}
{
    const {share: local} = fixture();
    local.start(...profile, true);
    local.session.ready = true;
    local.setVirtual(true);
    exit();
    check(local.pendingStartup() === pin, 'lost suspended profile across lock');
    local.setVirtual(false);
    Main.sessionMode.isLocked = true;
    advance(5000);
    check(!local.session && local.pendingStartup() === pin, 'lost profile while settling');
    Main.sessionMode.isLocked = false;
    advance(1500);
    check(local.session?.automatic, 'unlock failed to resume');
    local.destroy();
}
check(!timers.size, 'timer leak');
