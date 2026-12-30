"""Run the shipped menu logic in GJS without a graphical session or a bus."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest


class MenuTests(unittest.TestCase):
    def test_saved_profiles_opt_in_and_restore(self):
        self.run_menu(SCENARIO + """
const share = shell.inputShare, settings = shell.settings;
let key = '', rows = [], idle, hidden, calls = [];
settings.get_string = () => key;
settings.set_string = (_, value) => {key=value;return true;};
settings.set_value = (_, value) => {rows=value.deepUnpack();return true;};
settings.get_value = () => new GLib.Variant('a(sss)', rows);
const profile = 'f'.repeat(64);
share.session = {id:'acer', side:'right', ready:true, pin:profile};
const menu25 = new Menu();
share.drawProfiles(menu25);
menu25.find('Enregistrer').action();
check(rows.length === 1 && !key, 'implicit consent');
share.session = null;
share.drawProfiles(menu25);
menu25.find('Utiliser').action();
check(key === profile, 'startup not saved');
share.start = (...args) => calls.push(args);
GLib.timeout_add = (_p,_ms,cb) => {idle=cb;return 44;};
Main.sessionMode = {currentMode:'user'};
Main.overview = {visible:true, connect(_event,cb){hidden=cb;return 23;},disconnect(){hidden=null;}};
share.options(new Menu(), settings, true, NavigationItem);
idle();
check(!hidden, 'must not wait for overview dismissal');
check(calls.length === 1 && calls[0].join() === ['acer','right',profile,true].join(), 'wrong startup');
share.drawProfiles(menu25);
menu25.find('Oublier').action();
check(!key && rows.length === 0, 'left consent');
rows = [['bad/host','left',profile], ['acer','invalid',profile]];
key = profile;
check(!share.selected(), 'malformed profile');
""")

    def test_recent_startup_requires_explicit_click_and_ignores_stale_result(self):
        self.run_menu(SCENARIO + """
const share = shell.inputShare, settings = shell.settings;
let rows = [], key = '', callbacks = [];
settings.get_value = () => new GLib.Variant('a(sss)', rows);
settings.get_string = () => key;
settings.set_value = (_, value) => {rows=value.deepUnpack();return true;};
settings.set_string = (_, value) => {key=value;return true;};
const pin = 'a'.repeat(64);
const recent = [['acer','left',pin],['acer','left',pin],['lab','receive',pin],['lab','bad','x']];
Gio.SubprocessFlags = {STDOUT_PIPE:1,STDERR_SILENCE:2};
Gio.Subprocess = {new(args){
    check(args[1] === 'input-recent', 'unexpected action');
    return {communicate_utf8_async(_a,_b,cb){callbacks.push(() => cb(this, {}));},
        communicate_utf8_finish(){return [true, JSON.stringify(recent)];},
        get_successful(){return true;}, force_exit(){}};
}};
const panel = new Menu();
share.drawProfiles(panel);
share.drawProfiles(panel);
callbacks.shift()();
check(!panel.find('Activer au démarrage'), 'stale async result');
callbacks.shift()();
check(!key && !rows.length && !share.session, 'automatic opt in');
const actions = panel.items.filter(row => row.label?.text.startsWith('Activer au démarrage'));
check(actions.length === 1 && actions[0].label.text.includes('Bord gauche'), 'bad proposal');
actions[0].action();
check(key === pin && rows.length === 1 && !share.session, 'lost startup');
share.drawProfiles(panel);
callbacks.shift()();
check(!panel.find('Activer au démarrage'), 'duplicate activation');
panel.find('Désactiver').action();
check(!key && rows.length === 1, 'disable removed profile');
""")

    def test_input_share_status_and_guard(self):
        self.run_menu(SCENARIO + """
const share = shell.inputShare;
const listeners = {};
const emitter = {connect(name, cb){listeners[name] = cb; return name;},
    disconnect(name){delete listeners[name];}};
Main.layoutManager = emitter;
Main.sessionMode = {...emitter, currentMode:'user'};
Main.overview = {...emitter, visible:false};
let focus = null;
const global = {display:{...emitter, get_focus_window:()=>focus}};
let closed = 0, childArgs, line, onRead;
Gio.SubprocessFlags = {STDIN_PIPE:1, STDOUT_PIPE:2, STDERR_SILENCE:4};
Gio.Subprocess = {new(args, flags) {
    check(flags === 7, 'lifetime pipe missing');
    childArgs = args;
    return {get_stdin_pipe:()=>({close(){closed++;}}), get_stdout_pipe:()=>({})};
}};
Gio.DataInputStream = class {
    read_line_async(_priority, _token, cb){onRead = () => cb(this, {});}
    read_line_finish_utf8(){return [line];}
};
check(!shell.button.menu.find('Recevoir clavier et souris'), 'obsolete receiver');
const binding = 'f'.repeat(64);
check(shell.bridge.onInput('dell', binding) === 'STARTING', 'paired request');
check(childArgs.join() === 'distributed-desktops,input-share,dell,receive,--paired,' + binding, 'wrong receiver');
for (line of ['WAITING','PORTAL','ARMED']) onRead();
check(shell.bridge.onInput('dell', binding) === 'BUSY', 'second session');
check(share.icon.visible && share.stopRow.label.text.includes('dell'), 'armed indicator');
function navigate() {
    const session = share.session;
    for (const app of ['Terminal', 'org.remmina.Remmina', 'kwin_wayland', 'steam_app_49520']) {
        Main.overview.visible = true;
        listeners.showing?.();
        listeners.updated();
        focus = {get_title:()=>'', get_wm_class:()=>app, get_gtk_application_id:()=>null};
        listeners['notify::focus-window']?.();
        listeners['monitors-changed']?.();
        Main.overview.visible = false;
        listeners.hidden?.();
        check(share.session === session && share.icon.visible, 'navigation stopped ' + app);
    }
}
navigate();
share.stopRow.activate();
check(closed === 1 && !share.session && !share.icon.visible, 'manual stop');
onRead();
check(!share.session, 'stale callback');
Main.overview.visible = true;
let saved = [];
share.remember = (...args) => saved.push(args);
share.start('acer', 'right', null, false, false, true);
for (line of ['PROFILE ' + binding, 'PORTAL']) onRead();
check(!saved.length, 'unconfirmed profile saved');
for (line of ['ARMED','ARMED']) onRead();
check(share.session.ready && !share.session.entered && share.stopRow.label.text.includes('Tester le passage'),
    'activation mistaken for pointer entry');
line = 'ENTERED'; onRead();
check(share.session.entered && share.stopRow.label.text.includes('Passage détecté'), 'entry not confirmed');
check(saved.length === 1 && saved[0].join() === ['acer','right',binding,true].join(), 'save after ARMED');
navigate();
const sameChild = share.session.proc;
line = 'RECONNECT'; onRead();
check(!share.session.ready && !share.session.entered && !share.session.connected && share.icon.visible,
    'stale flags');
check(share.stopRow.label.text.includes('Reconnexion'), 'missing reconnect status');
for (line of ['WAIT_GNOME', 'PORTAL', 'ARMED']) onRead();
check(share.session.ready && !share.session.entered && share.session.connected && share.session.proc === sameChild,
    'replaced sharing process');
check(saved.length === 1, 'reconnect repeated opt-in');
Main.sessionMode.currentMode = 'unlock-dialog';
listeners.updated();
check(closed === 2 && !share.session, 'locked');
let nextStartup;
GLib.timeout_add = (_priority, _delay, callback) => {nextStartup = callback; return 44;};
share.selected = () => ['acer','left',binding];
Main.sessionMode.currentMode = 'user';
share.start('acer','left',binding,true);
for (line of ['RETRY','WAIT_GNOME','WAIT_UNLOCK']) onRead();
check(share.stopRow.label.text.includes('déverrouillage'), 'locked host status');
Main.sessionMode.currentMode = 'unlock-dialog';
listeners.updated();
check(!share.session && share.pendingStartup() === binding, 'lost pending connection');
check(nextStartup() === GLib.SOURCE_CONTINUE && !share.session, 'resumed while locked');
Main.sessionMode.currentMode = 'user';
nextStartup();
check(share.session.automatic && childArgs.includes('--resume'), 'pending connection not resumed');
share.stopRow.activate();
check(!share.pendingStartup(), 'restarted manual stop');
share.start('acer','left',binding);
check(childArgs.includes('--preset'), 'wrong manual command');
for (line of ['PORTAL', 'ARMED', 'RECONNECT', 'RETRY']) onRead();
check(share.pendingStartup() === binding, 'manual selected profile lost while waiting');
share.stopRow.activate();
line = 'ARMED'; onRead();
check(!share.session && !share.pendingStartup(), 'reconnect survived manual stop');
share.start('acer','left','e'.repeat(64));
for (line of ['PORTAL', 'ARMED', 'RECONNECT']) onRead();
check(!share.pendingStartup(), 'resumed a different profile');
share.stopRow.activate();
share.start('acer','left',binding,true);
line = 'PORTAL';
onRead();
Main.sessionMode.currentMode = 'unlock-dialog';
listeners.updated();
check(!share.session && !share.pendingStartup(), 'portal must not be replayed');
""")

    def test_input_session_is_explicit_lan_only_and_released(self):
        self.run_menu(SCENARIO + """
const share = shell.inputShare;
const calls = [];
const saved = share.start;
share.start = (id, side) => calls.push(id + '/' + side);
Gio.SubprocessFlags = {STDOUT_PIPE:1, STDERR_SILENCE:2};
let choice;
Gio.Subprocess = {new(args) {
    check(args.join() === 'distributed-desktops,input-layout,acer,right', 'wrong placement target');
    return {communicate_utf8_async(_in,_cancel,cb){cb(this, {});},
        communicate_utf8_finish(){return [true, choice];}, get_successful(){return true;}};
}};
const action = menu.find('Partager clavier et souris');
check(!action.menu, 'nested menu closes the host');
for (choice of ['', 'invalid', 'left', 'right', 'top', 'bottom'])
    action.action();
check(calls.join() === 'acer/left,acer/right,acer/top,acer/bottom', 'invalid menu');
rights[rights.indexOf('route:lan')] = 'route:wan';
shell.refresh();
check(!shell.list.items[0].menu.find('Partager clavier et souris'), 'WAN allowed');
let closed = 0, disconnected = 0;
Main.sessionMode = {disconnect(){disconnected++;}};
share.session = {signal:1, pipe:{close(){closed++;}}};
share.destroy();
share.destroy();
check(closed === 1 && disconnected === 1 && !share.session && !share.icon.visible, 'cleanup');
""")

    def test_isolated_resize_cannot_authorize_pointer_or_game_action(self):
        self.run_menu(SCENARIO + """
const probes = [], answers = [];
Gio.DBusCallFlags = {NO_AUTO_START:1};
Gio.DBus.session.call = (_bus, _path, _iface, method, arg, _type, flags, _ms, token, reply) => {
    probes.push(method);
    check(flags === 1 && token === shell.cancel && arg.deepUnpack()[0] === 801, 'bad attestation');
    reply({call_finish:()=>new GLib.Variant('(b)', [method === 'IsIsolatedClient'])}, {});
};
shell.isolatedScale.identify(801, value=>answers.push(value));
shell.isolatedPointer.identify(801, value=>answers.push(value));
shell.identifyIsolatedGame(801, value=>answers.push(value));
check(probes.join() === 'IsIsolatedClient,IsIsolatedPointerClient,IsIsolatedGameClient', 'wrong scope '+probes);
check(answers.join() === 'true,false,false', 'access leaked from resize '+answers);
""")

    def test_native_capture_only_falls_back_for_missing_method(self):
        self.run_menu(SCENARIO + """
const replies = [], methods = [];
Gio.DBusCallFlags = {NO_AUTO_START:1};
Gio.DBusError = {UNKNOWN_METHOD:1};
let unknown = true;
Gio.DBus.session.call = (_bus, _path, _iface, method, arg, _type, flags, _ms, token, reply) => {
    methods.push(method);
    check(flags === 1 && token === shell.cancel, 'unexpected activation');
    if (method === 'SetIsolatedPointer')
        check(arg.deepUnpack().join() === '800,true', 'unexpected action');
    reply({call_finish:()=>{
        if (method === 'IsIsolatedGameClient')
            return new GLib.Variant('(b)', [true]);
        throw {matches:(_domain, code)=> unknown && code === 1};
    }}, {});
};
shell.isolatedPointer.identify(800, value=>replies.push(value));
shell.setIsolatedPointer(800, true, value=>replies.push(value));
unknown = false;
shell.isolatedPointer.identify(800, value=>replies.push(value));
shell.setIsolatedPointer(800, true, value=>replies.push(value));
check(replies.join() === 'true,unavailable,false,error', 'unsafe fallback '+replies);
check(methods.filter(m=>m==='IsIsolatedGameClient').length === 1, 'replayed failed probe');
""")

    def test_pointer_switch_is_launch_scoped_and_excludes_mirrors(self):
        for mode, expected in (("default", "prefer-isolated"), ("capture", "app-isolated-pointer"),
                               ("mirror", "window-isolated"), ("normal", "prefer-direct"),
                               ("revoked", None)):
            with self.subTest(mode=mode):
                self.run_menu(SCENARIO + ALL_MODES +
                              "rights.push('window.share','view.open','app.pointer');" +
                              LAUNCH_SETUP.replace("org.gnome.Calculator.desktop", "steam.desktop") +
                              """
const pointer = results.find('Capturer la souris');
check(pointer && !pointer.state, 'capture must be explicit');
if ('MODE' !== 'default') pointer.toggle();
if ('MODE' === 'mirror') {
    results.find('Fenêtre déjà ouverte').toggle();
    check(!pointer.state && pointer.sensitive === false, 'capture enabled on a mirror');
}
if ('MODE' === 'revoked') rights.splice(rights.indexOf('app.pointer'), 1);
const baseCall = shell.call;
shell.call = (method, sig, args, reply) => {
    if (method === 'Launch') {
        check(args[3] === 'TARGET', 'unexpected mode '+args[3]);
        launches++;
        reply('launch');
    } else baseCall(method, sig, args, reply);
};
results.find('MODE' === 'normal' ? normal : safe).activate();
check(launches === ('MODE' === 'revoked' ? 0 : 1), 'failed revalidation');
""".replace('MODE', mode).replace('TARGET', str(expected)))

    def test_remmina_profile_is_not_an_active_view(self):
        self.run_menu(SCENARIO + """
rights.push('view.open');
const baseCall = shell.call;
shell.settings.get_string = key => key === 'source' ? '' : 'wrong';
shell.call = (method, sig, args, reply) => {
    if (method === 'OpenView') {
        check(args.slice(0,3).join() === 'acer,remmina-target,', 'wrong host');
        reply('view');
    } else baseCall(method, sig, args, reply);
};
shell.refresh();
menu = shell.list.items[0].menu;
check(!menu.find('Moonlight'), 'obsolete button');
menu.find('Voir · Remmina').action();
shell.finish('view', 'DONE', 'PROFILE_OPENED');
check(!shell.views.size && notifications.at(-1).includes('Profil Remmina'), 'phantom view');
menu.find('Voir · Remmina').action();
shell.finish('view', 'FAILED', 'AMBIGUOUS_PROFILE');
check(!shell.views.size && notifications.at(-1).includes('Plusieurs profils'), 'unexplained refusal');
menu.find('Voir · Remmina').action();
shell.finish('view', 'DONE', 'external-test');
check(shell.views.get('acer') === 'external-test', 'missing disconnect hint');
""")

    def test_existing_window_in_both_modes(self):
        for only in (False, True):
            for isolated in (False, True):
                target = ("window-" if only else "prefer-") + ("isolated" if isolated else "direct")
                self.run_menu(SCENARIO + ALL_MODES + "rights.push('window.share','view.open');" +
                              LAUNCH_SETUP + """
const share = results.find('Fenêtre déjà ouverte');
if (ONLY) share.toggle();
const baseCall = shell.call;
shell.call = (method, sig, args, reply) => {
    if (method === 'Launch') {
        check(args[3] === 'TARGET', 'wrong mode '+args[3]);
        launches++;
        reply('window');
    } else baseCall(method, sig, args, reply);
};
results.find(ISOLATED ? safe : normal).activate();
check(launches === 1, 'did not request window');
shell.finish('window', 'DONE', 'WINDOW_REQUESTED');
check(notifications.at(-1).includes('lecture seule'), 'missing consent instructions');
""".replace('TARGET', target).replace('ONLY', str(only).lower()).replace('ISOLATED', str(isolated).lower()))

    def test_show_game_without_launch(self):
        setup = LAUNCH_SETUP
        self.run_menu(SCENARIO + """
const Meta = {WindowType:{NORMAL:0}};
const game = {get_window_type:()=>0, get_title:()=>'Example Game',
    get_wm_class:()=>null, get_gtk_application_id:()=>null,
    minimized:true, unminimize(){this.minimized=false;}};
const global = {get_window_actors:()=>[{meta_window:game},
    {meta_window:{...game, get_title:()=>'Steam'}}]};
let focused;
Main.activateWindow = win => focused = win;
shell.button.menu.close = () => {};
""" + setup.replace("shell.gameWindows = () => [];", "")
           .replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop") + """
check(results.find('Normal · Waypipe') && !results.find('Démarrage demandé'), 'premature launch status');
check(!results.find('Échelles mixtes'), 'unexpected warning');
check(shell.gameWindows(rights).length === 1, 'Steam mistaken for game');
results.find('Afficher le jeu et lui rendre le focus souris').activate();
check(!launches && focused === game && !game.minimized, 'game not restored');
""")

    def test_focus_keeps_dx9_monitor_and_window_mode(self):
        setup = LAUNCH_SETUP
        self.run_menu(SCENARIO + """
let activated=false, monitor=2, fullscreen=false;
const game = {get_title:()=> 'Borderlands 2 (32-bit, DX9)',get_monitor:()=>monitor,
    move_to_monitor:i=>monitor=i, is_fullscreen:()=>fullscreen, make_fullscreen:()=>fullscreen=true};
Main.layoutManager = {primaryIndex:0};
Main.activateWindow = win => activated = win === game;
shell.button.menu.close = () => {};
""" + setup.replace("shell.gameWindows = () => [];", "shell.gameWindows = () => [game];")
           .replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop") + """
check(!results.find('Plein écran sur le moniteur principal'), 'direct fullscreen toggle');
results.find('Afficher le jeu et lui rendre le focus souris').activate();
check(activated && monitor===2 && !fullscreen && !launches, 'focus changed monitor or mode');
""")

    def test_search_only_shows_prompt(self):
        self.run_menu(SCENARIO + """
shell.reveal = ['acer', 'session', 'w1'];
shell.refresh();
results = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(results.find('Annuler') && sent === 1, 'search activated without consent');
shell.reveal = ['acer', 'obsolete', 'w1'];
shell.refresh();
results = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(!results.find('Annuler') && sent === 1, 'obsolete session offered');
""")

    def test_catalog_guidance(self):
        self.run_menu(SCENARIO + """
const prior = shell.call;
let failure = false;
shell.call = (method, sig, args, reply, fail) => {
    if (method !== 'ListApps') return prior(method, sig, args, reply);
    if (failure) return fail('CONTROL_KEY_MISSING');
    reply([['org.gnome.Calculator.desktop', 'Calculator']], '');
};
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
menu.find('Applications').activate();
check(results.find('Configurer le lancement') && results.find('Catalogue uniquement'), 'no guidance');
failure = true;
menu.find('Applications').activate();
check(results.find('clé privée') && results.find('Gérer les ordinateurs'), 'error lost');
check(shell.accessMessage('CONTROL_KEY_MISSING').includes('clé privée'), 'wrong message');
""")

    def test_scroll_signals_installed_shell(self):
        # Inspect actual St types without starting a compositor or mapping a widget.
        paths = "/usr/lib64/mutter-51:/usr/lib64/gnome-shell"
        if not Path("/usr/lib64/gnome-shell/St-51.typelib").exists():
            self.skipTest("GNOME Shell 51 typelib unavailable")
        source = Path(__file__).resolve().parents[1] / "extension/extension.js"
        signals = re.findall(r"viewport[.]connect[(]['\"]([^'\"]+)", source.read_text())
        self.assertTrue(signals)
        script = """
imports.gi.versions.St = '51';
const {St, GObject} = imports.gi;
const properties = St.ScrollView.list_properties().map(p => p.name);
for (const signal of ARGV) {
    const [name, detail] = signal.split('::');
    if (!GObject.signal_lookup(name, St.ScrollView) ||
        (name === 'notify' && !properties.includes(detail)))
        throw Error('Invalid St.ScrollView signal: ' + signal);
}
"""
        subprocess.run(["gjs", "-c", script, *signals], check=True, timeout=5,
                       env=dict(os.environ, GI_TYPELIB_PATH=paths, LD_LIBRARY_PATH=paths))

    def test_scroll_catalog(self):
        self.run_menu(SCENARIO + """
const prior = shell.call;
shell.call = (method, sig, args, reply) => {
    if (method !== 'ListApps') return prior(method, sig, args, reply);
    if (args[2]) return reply([['steam.desktop','Steam']], '');
    reply(Array.from({length:100}, (_,i)=> ['other.desktop','Row '+i]), '100');
};
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
menu.find('Applications').activate();
const viewport = results.actor;
viewport.mapped = true;
viewport.style = '';
viewport['notify::mapped']();
check(viewport.policy.join() === '0,1' && viewport.style.includes('max-height'), 'overflow');
check(results.find('Row 99') && viewport.enable_touch_scrolling, 'missing rows');
const next = results.find('Page suivante');
next.get_allocation_box = () => ({y1:3000,y2:3030});
next['key-focus-in']();
check(viewport.vadjustment.focus === undefined, 'passive focus');
Clutter.EventType = {KEY_PRESS: 1};
Clutter.get_current_event = () => ({type: () => Clutter.EventType.KEY_PRESS});
next['key-focus-in']();
check(viewport.vadjustment.focus.join() === '3000,3030', 'keyboard');
viewport.vadjustment.value = 2500;
next.activate();
check(viewport.vadjustment.value === 0 && results.find('Steam'), 'reset page');
results.find('Page précédente').activate();
check(results.find('Row 99') && !results.find('Page précédente'), 'previous page');
""")

    def test_overview_is_optional(self):
        self.run_menu(SCENARIO + """
check(!shell.activities && shell.auto.entries.has('acer'), 'panel depends on overview');
shell.overviewToggle.toggle();
check(Boolean(shell.activities), 'opt in');
shell.overviewToggle.toggle();
check(!shell.activities && shell.auto.entries.has('acer'), 'overview still attached');
""")

    def test_panel_return(self):
        self.run_menu(SCENARIO + """
check(shell.returnLabel.visible && shell.list.items[0].label.text.includes('↩'), 'missing indicator');
const hostMenu = shell.list.items[0].menu;
hostMenu.find('Bureaux').activate();
const prompt = hostMenu.items.find(row => row instanceof Menu);
prompt.find('Revenir au bureau précédent').activate();
check(prompt.find('Annuler') && sent === 1, 'panel skipped consent');
vanish();
check(!shell.returnLabel.visible && !shell.hostRows.size, 'stale shortcut');
""")

    def test_tiling_priority(self):
        self.run_menu(SCENARIO.replace("shell.enable();", """
let changed, disconnected = false;
const uuid = 'o-tiling@oliwebd.github.com';
Main.extensionManager = {
    lookup(id) {check(id === uuid, 'wrong tiler'); return {uuid, state: 1};},
    connect(signal, fn) {check(signal === 'extension-state-changed', signal); changed = fn; return 9;},
    disconnect(id) {disconnected = id === 9;},
};
shell.windows = () => [];
shell.enable();
check(shell.fitter.delegated, 'already enabled');
""") + """
rights.push('app.prepare');
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
menu.find('Fenêtres Waypipe').activate();
check(results.find('O-Tiling'), 'missing status');
changed(null, {uuid: 'other', state: 2});
check(shell.fitter.delegated, 'unrelated change');
for (const state of [7, 2, 8, 1, 3, 2]) {
    changed(null, {uuid, state});
    check(shell.fitter.delegated === [7, 8, 1].includes(state), 'state ' + state);
}
menu.find('Fenêtres Waypipe').activate();
check(!results.find('O-Tiling'), 'stale status');
shell.stopTilingWatch();
check(disconnected, 'signal leak');
""")

    def test_hybrid(self):
        self.run_menu(SCENARIO + HYBRID)

    def test_exactly_two_launch_choices(self):
        for app in ("org.gnome.Calculator.desktop", "editor.desktop", "steam.desktop", "steam_app_49520.desktop"):
            isolated = "game-isolated" if app == "steam_app_49520.desktop" else "app-isolated"
            for target in ("current", isolated):
                with self.subTest(app=app, target=target):
                    self.run_menu(SCENARIO + ALL_MODES +
                                  LAUNCH_SETUP.replace("org.gnome.Calculator.desktop", app)
                                  .replace("auto,current", "auto," + target) +
                                  ("const choice = normal;" if target == "current" else "const choice = safe;") +
                                  LAUNCH)

    def test_app_isolation_requires_current_capability(self):
        for right in ("app.safe", "app.isolated"):
            with self.subTest(right=right):
                revoke = f"rights.splice(rights.indexOf('{right}'), 1);"
                self.run_menu(SCENARIO + ALL_MODES + revoke + LAUNCH_SETUP + UNAVAILABLE)
                self.run_menu(SCENARIO + ALL_MODES + LAUNCH_SETUP + """
const item = results.find(safe);
check(!results.find('Windows (Super)'), 'game controls in generic app');
""" + revoke + """
item.activate();
check(!launches, 'stale app isolation');
""")

    def test_route_change_blocks_both_launches(self):
        for choice in ("normal", "safe"):
            with self.subTest(choice=choice):
                self.run_menu(SCENARIO + ALL_MODES + LAUNCH_SETUP + f"""
rights.splice(rights.indexOf('route:lan'), 1, 'route:wan');
results.find({choice}).activate();
check(!launches && results.find('Droits ou réseau modifiés'), 'stale route');
""")

    def test_dynamic_game_eligibility(self):
        self.run_menu(SCENARIO + ALL_MODES + "rights.push('game.app:org.gnome.Calculator.desktop');" +
                      LAUNCH_SETUP + """
check(results.find('Windows (Super)'), 'declared game ignored');
""")
        self.run_menu(SCENARIO + ALL_MODES + LAUNCH_SETUP.replace("org.gnome.Calculator.desktop", "steam_app_999.desktop")
                      .replace("'Calculator'", "'Borderlands 2'") + """
check(!results.find('Windows (Super)') && results.find(safe).action, 'title inferred as game');
""")

    def test_extension_contains_no_reference_machine_or_game_literals(self):
        root = Path(__file__).resolve().parents[1] / "extension"
        for path in sorted(root.rglob("*")):
            if path.suffix in {".js", ".po", ".xml", ".json"}:
                with self.subTest(file=path.name):
                    self.assertIsNone(re.search(r"(?i)\b(?:acer|dell|codex)\b|borderlands|49520|/home/[^/]+/|192\.168\.250\.", path.read_text()))

    def test_restore_only_verified_isolated_game_on_primary(self):
        self.run_menu(SCENARIO + RESTORE + """
restore();
check(!changes.length && replies.size === 2, 'moved before identification');
replies.get(802)(true);
check(!changes.length, 'moved without ruling out a second game');
replies.get(801)(false);
tick(); tick();
check(!delays.size, 'placement timer leaked');
check(changes.sort().join() === ['802:activate','802:fullscreen','802:move:2','802:unminimize'].join(),
      'wrong restoration: ' + changes);
check(sent === 1, 'restoration sent a remote action');
""")

    def test_restore_ignores_old_action_and_refreshes_fullscreen_on_primary(self):
        self.run_menu(SCENARIO + RESTORE + """
restore();
const old = new Map(replies);
wins[2].move_to_monitor(2);
wins[2].make_fullscreen();
wins[2].minimized = false;
changes.length = 0;
restore();
old.get(801)(true);
old.get(802)(false);
check(!changes.length, 'previous action moved an unrelated window');
replies.get(801)(false);
replies.get(802)(true);
check(changes.join() === '802:activate', 'unnecessary move: ' + changes);
tick();
check(changes.at(-1) === '802:unfullscreen', 'no delayed refresh');
tick();
check(changes.at(-1) === '802:fullscreen' && delays.size === 0, 'fullscreen not restored');

""")

    def test_manual_refresh_bounds_released_on_completion_cancel_close_or_disable(self):
        for action in ("tick()", "shell.cancelGameRestore()", "wins.pop(); tick()", "shell.disable()"):
            with self.subTest(action=action):
                self.run_menu(SCENARIO + RESTORE + """
const game = wins[2];
game.make_fullscreen();
const bounds = shell.isolatedBounds;
check(shell.isolatedScale.bounds === bounds, 'missing shared bounds');
bounds.begin = win => {
    check(win === game && win.is_fullscreen(), 'late clip');
    changes.push('begin');
};
bounds.end = win => {
    check(win === game && (!wins.includes(win) || win.is_fullscreen()), 'early clip release');
    changes.push('end');
};
shell.isolatedScale.destroy = () => changes.push('scale');
bounds.destroy = () => changes.push('bounds');
restore();
replies.get(801)(false);
replies.get(802)(true);
tick();
check(changes.slice(-2).join() === 'begin,802:unfullscreen', 'wrong start');
changes.length = 0;
""" + action + """
tick();
const expected = wins.includes(game) ? ['802:fullscreen', 'end'] : ['end'];
if (!shell.isolatedBounds)
    expected.push('scale', 'bounds');
check(changes.join() === expected.join() && !delays.size, 'wrong cleanup: ' + changes);
""")

    def test_primary_refresh_recovers_from_old_windowed_coordinates(self):
        self.run_menu(SCENARIO + RESTORE + """
const game = wins[2];
game.make_fullscreen();
const unmake = game.unmake_fullscreen;
game.unmake_fullscreen = () => { unmake(); game.move_to_monitor(1); };
changes.length = 0;
restore();
replies.get(801)(false);
replies.get(802)(true);
tick();
check(!game.is_fullscreen() && game.get_monitor() === 1, 'missing simulated old geometry');
tick(); tick();
check(game.is_fullscreen() && game.get_monitor() === 2, 'lost primary monitor');
check(!delays.size && changes.slice(-2).join() === '802:move:2,802:fullscreen', 'wrong order or loop');
""")

    def test_user_move_cancels_primary_refresh(self):
        self.run_menu(SCENARIO + RESTORE + """
restore();
replies.get(801)(false);
replies.get(802)(true);
check(delays.size === 1 && wins[2].get_monitor() === 2, 'missing delayed action');
wins[2].move_to_monitor(1);
changes.length = 0;
tick(); tick();
check(!changes.length && !delays.size, 'fought a manual move');
""")

    def test_restore_denies_missing_ambiguous_or_stale_game(self):
        for scenario in (
            "replies.get(801)(false); replies.get(802)(false);",
            "replies.get(801)(true); replies.get(802)(true);",
            "wins.pop(); replies.get(801)(false); replies.get(802)(true);",
            "wins[2].get_pid=()=>900; replies.get(801)(false); replies.get(802)(true);",
            "shell.cancel = new Gio.Cancellable(); replies.get(801)(false); replies.get(802)(true);",
            "Main.sessionMode.currentMode='unlock-dialog'; replies.get(801)(false); replies.get(802)(true);",
            "Main.layoutManager.primaryIndex=-1; replies.get(801)(false); replies.get(802)(true);",
        ):
            with self.subTest(scenario=scenario):
                self.run_menu(SCENARIO + RESTORE + "restore(); " + scenario + """
tick(); tick();
check(!changes.length, 'changed a window after invalidation: ' + changes);
""")

    def test_isolated_pointer_hint_in_options(self):
        self.run_menu(SCENARIO + """
const options = shell.button.menu.find('Options').menu;
const hint = options.find('Mode isolé');
check(hint && hint.label.text.includes('clic pour capturer') &&
      hint.label.text.includes('Windows (Super)') && !hint.action,
      'isolated mode needs click and Super instructions');
check(options.find('Mode direct').label.text.includes('Super + Maj + F11'),
      'direct release shortcut must remain distinct');
""")

    def test_isolated_game_needs_current_local_capability(self):
        setup = LAUNCH_SETUP.replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop")
        self.run_menu(SCENARIO + "rights.push('app.safe', 'app.isolated');" + setup + UNAVAILABLE)
        for right in ('game.isolated', 'game.modes', 'game.app:steam_app_49520.desktop'):
            with self.subTest(right=right):
                self.run_menu(SCENARIO + ALL_MODES + setup + """
const item = results.find(safe);
const hint = results.find('Windows (Super)');
check(hint && hint.label.text.includes('caméra') && hint.label.text.includes('libérer la souris') &&
      hint.label.text.includes('cliquez dans le jeu') && !results.find('Ctrl droit'),
      'missing camera capture and release instructions');
rights.splice(rights.indexOf('""" + right + """'), 1);
item.activate();
check(!launches, 'stale isolated mode was launched');
""")

    def test_legacy_game_modes(self):
        setup = LAUNCH_SETUP.replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop")
        self.run_menu(SCENARIO + ALL_MODES + setup.replace(", 'game.modes'", "") + UNAVAILABLE)

    def test_restores_saved_mode(self):
        self.run_menu(SCENARIO.replace("let enabled = false;", "let enabled = true;") + """
check(shell.auto.entries.has('acer'), 'mode lost on startup');
check(enabled && sent === 1, 'unexpected activation on startup');
""")

    def test_one_menu_per_host_after_refresh(self):
        self.run_menu(SCENARIO + """
shell.call = (method, signature, args, reply) => {
    if (method === 'GetSnapshot')
        reply(2, [['acer', 'Acer', 'online', rights], ['lab', 'Studio', 'online', ['route:wan', 'catalog.list']]]);
    else if (method === 'ListWorkspaces')
        check(args[0] === 'acer', 'WAN auto import');
};
for (let i = 0; i < 3; i++)
    shell.refresh();
check(shell.hostRows.size === 2 && shell.list.items.length === 2, 'duplicate host');
const studio = shell.list.find('Studio').menu;
check(studio.find('Applications') && !studio.find('Bureaux') && !studio.find('Partager clavier'), 'rights leaked');
check(shell.list.find('Acer').menu.find('Bureaux'), 'lost authorized action');
""")

    def test_automatic_mode(self):
        self.run_menu(SCENARIO + AUTOMATIC)

    def test_reconnection(self):
        self.run_menu(RECONNECT)

    def test_navigation_lifetime(self):
        self.run_menu(LIFETIME)

    def test_workspace_consent(self):
        self.run_menu(SCENARIO)

    def test_confirm_return(self):
        self.run_menu(SCENARIO + RETURN + SUCCESS)

    def test_revision_changes_during_confirmation(self):
        self.run_menu(SCENARIO + RETURN + REVISION_CHANGED)

    def test_invalidate_return(self):
        self.run_menu(SCENARIO + RETURN + INVALIDATE)

    def run_menu(self, scenario):
        source = Path(__file__).resolve().parents[1] / "extension/extension.js"
        code = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "menu.js"
            hybrid = (source.parent / "hybrid.js").read_text()
            tiling = "\n".join(line for line in (source.parent / "tiling.js").read_text().splitlines()
                                if not line.startswith("import "))
            share = "\n".join(line for line in (source.parent / "inputShare.js").read_text().splitlines()
                              if not line.startswith("import "))
            module.write_text(STUBS + share + tiling + hybrid + (source.parent / "errors.js").read_text() + code + DRAIN + scenario)
            result = subprocess.run(["gjs", "-m", module], capture_output=True,
                                    timeout=5, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


STUBS = """
import GLib from 'gi://GLib';
const _ = text => text;
const GObject = {registerClass: klass => klass};
const notifications = [];
function gameOptions() {}
function measureLink() {}
const ExtensionState = {ACTIVE:1, INACTIVE:2, ERROR:3, DEACTIVATING:7, ACTIVATING:8};
class ImportedWindows {setDelegated(value){this.delegated=value;} clear(){} start(){} destroy(){} track(){} forget(){}}
class GamePointer {sync(){} destroy(){}}
class IsolatedPointer {constructor(_settings, identify){this.identify = identify;} destroy(){}}
class IsolatedBounds {begin(){} end(){} destroy(){}}
class IsolatedScale {constructor(identify, busy, bounds){this.identify = identify; this.bounds = bounds;} destroy(){}}
class Corner {start(){} destroy(){}}
class DisplayLink {addHost(){} sync(){} draw(){} destroy(){}}
class DisplayResume {observe(){}}
const runDisplay = () => {};
class Screens {item = {menu: new Menu()}; refresh() {} destroy() {}}
class Activities {draw() {} clear() {} destroy() {}}
const Main = {extensionManager: {connect(){return 1;}, lookup(){return null;}, disconnect(){}}, notify: (_title, message) => notifications.push(message)};
class Extension {}
class WorkspaceBridge {destroy(){}}
class SessionRestore {destroy(){}}
let vanish;
Main.panel = {addToStatusArea() {}};
const PanelMenu = {Button: class {menu = new Menu(); add_child() {} destroy(){}}};
const Clutter = {ActorAlign: {CENTER: 0}};
const St = {PolicyType: {NEVER: 0, AUTOMATIC: 1}, ScrollView: class {
    constructor(props) { Object.assign(this, props); }
    vadjustment = {clamp_page(a, b) { this.focus = [a,b]; }};
    set_policy(x, y) { this.policy = [x,y]; }
    set_style(style) { this.style = style; }
    connect(signal, callback) { this[signal] = callback; }
}, Icon: class {}, Label: class {}, BoxLayout: class {add_child() {}}};
const Gio = {
    Cancellable: class {cancel() {} is_cancelled() {return false;}},
    DBus: {session: {signal_subscribe() {}}},
    DBusSignalFlags: {}, BusType: {}, BusNameWatcherFlags: {},
    NetworkMonitor: {get_default: () => ({connect() { return 1; }, disconnect() {}})},
    bus_watch_name(type, name, flags, appeared, lost) { vanish = lost; },
};
class Item {
    constructor(...args) { this._init(...args); }
    _init(text) { this.icon = {}; this.label = {text, add_style_class_name() {}}; }
    connect(name, callback) {this[name] = callback;}
    grab_key_focus() {}
    insert_child_at_index() {}
}
class Menu {
    open() {}
    connect() {}
    items = [];
    addMenuItem(item) { this.items.push(item); }
    addAction(text, action) { this.items.push({action, label: {text}}); }
    removeAll() { this.items = []; }
    find(text) { return this.items.find(item => item.label?.text?.includes(text)); }
}
const PopupMenu = {
    PopupSeparatorMenuItem: Item,
    PopupMenuItem: Item,
    PopupSwitchMenuItem: class extends Item {
        constructor(text, state) { super(text); this.state = state; }
        setSensitive(value) { this.sensitive = value; }
        setToggleState(value) { this.state = value; }
        toggle() { this.state = !this.state; this.toggled(this, this.state); }
    },
    PopupSubMenuMenuItem: class extends Item {menu = new Menu();},
    PopupMenuSection: Menu,
};
"""


RESTORE = """
const Meta = {WindowType:{NORMAL:0}, WindowClientType:{WAYLAND:1,X11:2}};
const changes = [], replies = new Map(), delays = new Map();
let timerId = 0;
GLib.timeout_add = (_priority, ms, cb) => {
    check(ms > 0 && ms <= 1000, 'unexpected monitor delay');
    delays.set(++timerId, cb);
    return timerId;
};
GLib.Source.remove = id => delays.delete(id);
function tick() {
    for (const [id, cb] of [...delays]) {
        delays.delete(id);
        check(!cb(), 'recurring placement timer');
    }
}
function compositor(pid) {
    let monitor = 1, fullscreen = false;
    return {
        get_pid:()=>pid, get_client_type:()=>1, get_window_type:()=>0, get_transient_for:()=>null,
        get_title:()=> 'KDE Wayland Compositor WL-0 — Press right control key to grab pointer',
        get_monitor:()=>monitor, move_to_monitor(i) { monitor = i; changes.push(pid+':move:'+i); },
        is_fullscreen:()=>fullscreen,
        make_fullscreen() { fullscreen = true; changes.push(pid+':fullscreen'); },
        unmake_fullscreen() { fullscreen = false; changes.push(pid+':unfullscreen'); },
        minimized:true, unminimize() { this.minimized = false; changes.push(pid+':unminimize'); },
    };
}
const wins = [{...compositor(800),get_client_type:()=>2}, compositor(801), compositor(802)];
const global = {get_window_actors:()=>wins.map(meta_window=>({meta_window}))};
Main.layoutManager = {primaryIndex:2, monitors:[{}, {}, {}]};
Main.sessionMode = {currentMode:'user'};
Main.activateWindow = win => changes.push(win.get_pid()+':activate');
shell.button.menu.close = () => {};
shell.identifyIsolatedGame = (pid,done)=>replies.set(pid,done);
const restore = () => shell.button.menu.find('Options').menu.find('Ramener le jeu isolé').action();
"""

SCENARIO = """
function check(value, msg) { if (!value) throw new Error(msg); }
const shell = new Computers();
let enabled = false;
shell.getSettings = () => ({get_string: () => '', get_boolean: () => enabled, set_boolean: (_, v) => enabled = v});
const rights = ['workspaces.list', 'catalog.list', 'route:lan',
    'game.app:steam_app_49520.desktop', 'game.class:steam_app_49520', 'game.title:Example Game'];
let session = 'session';
let active = 'w1';
let ids = ['w1', 'w2'];
let host = 'acer';
let sent = 0;
let revision = 12;
let listed = 0;
shell.call = (method, signature, args, reply) => {
    if (method === 'GetSnapshot')
        reply(1, [[host, 'Acer', 'online', rights]]);
    else if (method === 'ListWorkspaces') {
        listed++;
        reply(session, revision, ids.map(id =>
            [id, id === 'w1' ? 'Alpha' : 'Beta', active === id, 1]));
    } else if (method === 'ListApps')
        reply([['calculator.desktop', 'Calculatrice']], '');
    else if (method === 'ActivateWorkspace') {
        check(args.slice(0, 4).join() === (sent ? 'acer,session,w1,14' : 'acer,session,w2,12'), 'stale target');
        active = args[2];
        sent++;
        revision++;
        reply('op');
    } else {
        throw new Error(method);
    }
};
shell.enable();
let menu = shell.list.items[0].menu;
let results = menu.items.find(row => row instanceof Menu);
check(!menu.find('Moonlight') && !menu.find('Remmina'), 'view permission');
menu.find('Applications').activate();
check(!results.find('Calculatrice').action, 'launch permission');
menu.find('Bureaux').activate();
check(results.find('Lecture seule') && !results.find('Beta').action, 'read-only menu');
rights.push('workspace.activate');
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
menu.find('Bureaux').activate();
results.find('Beta').activate();
check(results.find('Remmina'), 'missing warning');
results.find('Annuler').activate();
check(sent === 0, 'cancel');
results.find('Beta').activate();
results.find('Activer ce bureau').activate();
check(sent === 1, 'expected one operation');
const before = listed;
shell.finish('op', 'DONE', '');
shell.finish('op', 'DONE', '');
check(listed === before + 1 && sent === 1 && results.find('Beta').label.text.includes('actif'),
      'completion should refresh once');
check(notifications.length === 1 && notifications[0].includes('confirmé'), 'unconfirmed');
"""

RETURN = """
function reopen() {
    shell.refresh();
    menu = shell.list.items[0].menu;
    results = menu.items.find(row => row instanceof Menu);
    menu.find('Bureaux').activate();
    return results.find('Revenir au bureau précédent');
}
check(reopen()?.action, 'return missing after reopening');
"""

SUCCESS = """
reopen().activate();
check(results.find('Remmina'), 'return warning');
results.find('Annuler').activate();
check(sent === 1, 'cancelled return sent');
ids.reverse();
revision++;
reopen().activate();
const count = listed;
results.find('Activer ce bureau').activate();
check(sent === 2 && listed > count, 'return must reread before sending');
shell.finish('op', 'DONE', '');
shell.finish('op', 'DONE', '');
check(sent === 2 && active === 'w1', 'return repeated or wrong target');
"""

INVALIDATE = """
const saved = shell.returns.get('acer');
for (const mutate of [
    () => { session = 'another'; },
    () => { active = 'w1'; },
    () => { ids = ['w2']; },
    () => { rights.splice(rights.indexOf('workspace.activate'), 1); },
    () => { host = 'other'; },
    () => { vanish(); },
]) {
    shell.returns.set('acer', saved);
    mutate();
    check(!reopen(), 'invalid return offered: ' + mutate);
    session = 'session';
    active = 'w2';
    ids = ['w1', 'w2'];
    host = 'acer';
    if (!rights.includes('workspace.activate')) rights.push('workspace.activate');
}
shell.returns.set('acer', saved);
reopen().activate();
session = 'new-session';
results.find('Activer ce bureau').activate();
check(sent === 1, 'stale return sent');
"""

REVISION_CHANGED = """
reopen().activate();
revision++;
results.find('Activer ce bureau').activate();
check(sent === 1, 'return sent after revision changed during confirmation');
"""

HYBRID = """
rights.push('app.prepare');
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
const spaces = [{}, {}];
let moved = null;
let placed = null;
const win = {get_title: () => 'Alpha', is_on_all_workspaces: () => false,
    get_workspace: () => spaces[0], change_workspace: space => moved = space,
    get_monitor: () => 0, move_to_monitor: index => placed = index};
Main.layoutManager = {monitors: [{index: 0}, {index: 1}]};
shell.windows = () => [win];
shell.localSpaces = () => spaces;
menu.find('Fenêtres Waypipe').activate();
results.find('Associer une fenêtre').activate();
results.find('Alpha').activate();
check(shell.hybrid.links.size === 0, 'no implicit association');
results.find('Associer cette fenêtre').activate();
check(shell.hybrid.links.get(win) === 'acer', 'missing association');
results.find('Alpha').activate();
results.find('Déplacer vers le bureau local 2').activate();
check(moved === spaces[1], 'wrong workspace');
results.find('Alpha').activate();
results.find('Déplacer vers l’écran local 2').activate();
check(placed === 1, 'wrong monitor');
check(!shell.hybrid.move('other', win, [win], spaces[0], spaces), 'wrong host');
check(!shell.hybrid.move('acer', win, [], spaces[0], spaces), 'closed window');
results.find('Alpha').activate();
results.find('Dissocier').activate();
check(shell.hybrid.links.size === 0, 'unlink failed');
"""

ALL_MODES = "rights.push('game.isolated', 'app.isolated', 'app.safe');"

UNAVAILABLE = """
check(results.find(normal).action && !results.find(safe).action, 'unsafe fallback');
check(results.find('Compatibilité accrue indisponible'), 'missing dependency warning');
check(!results.find('Windows (Super)'), 'misleading camera hint');
"""

LAUNCH_SETUP = """
const normal = 'Normal · Waypipe';
const safe = 'Compatibilité accrue · plein écran isolé sans MangoHud';
shell.gameWindows = () => [];
rights.push('app.prepare', 'game.modes');
shell.settings = {get_string: () => 'auto'};
const original = shell.call;
let launches = 0;
shell.call = (method, sig, args, reply) => {
    if (method === 'ListApps')
        reply([['org.gnome.Calculator.desktop', 'Calculator'], ['other.desktop', 'Unknown']], '');
    else if (method === 'Launch') {
        check(args.slice(0, 4).join() === 'acer,org.gnome.Calculator.desktop,auto,current', 'bad launch');
        launches++;
        reply('launch');
    } else
        original(method, sig, args, reply);
};
shell.refresh();
menu = shell.list.items[0].menu;
results = menu.items.find(row => row instanceof Menu);
menu.find('Applications').activate();
check(results.find('Unknown').action, 'generic launcher missing');
results.find('Unknown').activate();
check(results.find(normal), 'generic consent missing');
results.find('Annuler').activate();
results.find('Calculator').activate();
"""

LAUNCH = """
check(results.find('Waypipe · lan'), 'missing route');
const actions = results.items.filter(item => item.action).map(item => item.label.text);
check(actions.join('|') === ['Annuler', normal, safe].join('|'), 'unexpected choices ' + actions);
const stale = results.find(choice);
results.find('Annuler').activate();
stale.activate();
check(!launches, 'cancel launched');
results.find('Calculator').activate();
const confirm = results.find(choice);
confirm.activate();
confirm.activate();
check(launches === 1, 'repeated launch');
const progress = results.find('Demande reçue');
check(progress && !results.find('Demande en cours'), 'missing acknowledgement');
shell.finish('launch', 'DONE', 'START_REQUESTED');
check(notifications.at(-1).includes('Waypipe') && results.find('Demande transmise') === progress, 'missing feedback');
check(!results.find('Demande en cours') && !results.find('Demande reçue'), 'obsolete progress');
menu.find('Applications').activate();
results.find('Calculator').activate();
rights.splice(rights.indexOf('app.prepare'), 1);
results.find(choice).activate();
check(launches === 1, 'revoked permission');
"""

DRAIN = """
const defer = NavigationItem.prototype.activate;
function drain() {
    const loop = GLib.MainContext.default();
    while (loop.pending())
        loop.iteration(false);
}
NavigationItem.prototype.activate = function () {
    defer.call(this);
    drain();
};
"""

LIFETIME = """
let clicks = 0;
const row = new NavigationItem('row', () => clicks++);
defer.call(row);
defer.call(row);
if (clicks) throw Error('actor destroyed during click');
drain();
if (clicks !== 1) throw Error('duplicate callback');
defer.call(row);
row.destroy();
drain();
if (clicks !== 1) throw Error('ran after disposal');
"""

AUTOMATIC = """
const initial = listed;
check(!shell.button.menu.find('Mode bureau hybride') && !shell.imported, 'obsolete menu');
check(shell.auto.entries.has('acer') && shell.list.items.length === 1, 'single automatic host');
check(shell.list.items[0].label.text.includes('En ligne'), 'missing online state');
shell.refresh();
check(listed === initial && shell.list.items.length === 1, 'duplicate import');
const hostMenu = shell.list.items[0].menu;
check(hostMenu.find('Applications') && hostMenu.find('Bureaux') && hostMenu.find('Partager clavier'), 'host actions');
hostMenu.find('Bureaux').activate();
results = hostMenu.items.find(row => row instanceof Menu);
results.find('Alpha').activate();
check(sent === 1 && results.find('Annuler'), 'import must not activate');
rights.splice(rights.indexOf('workspace.activate'), 1);
shell.refresh();
shell.list.items[0].menu.find('Bureaux').activate();
results = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(!results.find('Alpha').action && results.find('Lecture seule'), 'read-only');
vanish();
check(!shell.auto.entries.size && !shell.hostRows.size, 'stale cards after service loss');
"""

RECONNECT = """
const tasks = new Map();
const queue = [];
let now = 10;
const imports = new WorkspaceImports((id, done, fail) => queue.push({id, done, fail}), () => {},
    () => now, (ms, cb) => { tasks.set(ms, cb); return ms; }, ms => tasks.delete(ms));
const hosts = [['lan', 'LAN', '', ['route:lan', 'workspaces.list']],
    ['wan', 'WAN', '', ['route:wan', 'workspaces.list']],
    ['no', 'NO', '', ['route:lan', 'app.prepare']]];
imports.sync(hosts);
imports.sync(hosts, true);
if (queue.length !== 1 || queue[0].id !== 'lan') throw Error('duplicate or wrong route');
for (const delay of [1000, 2000, 4000, 8000, 16000, 30000]) {
    queue.shift().fail('HOST_OFFLINE');
    const cb = tasks.get(delay);
    if (!cb) throw Error('backoff ' + delay);
    tasks.delete(delay);
    now += delay;
    cb();
}
queue.shift().fail('HOST_KEY_CHANGED');
if (tasks.size) throw Error('host key retry');
imports.sync(hosts, true);
imports.stop();
queue.shift().done('session', 1, []);
if (imports.entries.size) throw Error('late response');
imports.sync(hosts);
queue.shift().fail('SSH_REFUSED');
imports.sync([]);
if (tasks.size) throw Error('stale timer');
"""
