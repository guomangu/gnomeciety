"""Run the shipped menu logic in GJS without a graphical session or a bus."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest


class MenuTests(unittest.TestCase):
    def test_show_game_without_launch(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0]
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
check(results.find('Mode par défaut') && !results.find('Démarrage demandé'), 'premature launch status');
check(!results.find('Échelles mixtes'), 'unexpected warning');
check(shell.gameWindows(rights).length === 1, 'Steam mistaken for game');
results.find('Afficher le jeu et lui rendre le focus souris').activate();
check(!launches && focused === game && !game.minimized, 'game not restored');
""")

    def test_focus_keeps_dx9_monitor_and_window_mode(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0]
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
shell.mode.toggle();
check(!shell.activities && shell.imported.find('Alpha'), 'panel depends on overview');
shell.overviewToggle.toggle();
check(Boolean(shell.activities), 'opt in');
shell.overviewToggle.toggle();
check(!shell.activities && shell.imported.find('Alpha'), 'overview still attached');
""")

    def test_panel_return(self):
        self.run_menu(SCENARIO + """
check(shell.returnLabel.visible && shell.returnLabel.text.includes('acer'), 'missing shortcut');
shell.shortcuts.items[0].activate();
const prompt = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(prompt.find('Annuler') && sent === 1, 'panel skipped consent');
vanish();
check(!shell.returnLabel.visible && !shell.shortcuts.items.length, 'stale shortcut');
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

    def test_launch(self):
        self.run_menu(SCENARIO + LAUNCH)
        self.run_menu(SCENARIO + LAUNCH.replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop")
                      .replace("auto,current", "auto,restart-steam")
                      .replace("const confirm = results.find('Lancer avec Waypipe');", """
results.find('Relancer Steam et ouvrir le jeu…').activate();
const stale = results.find('Quitter Steam et lancer le jeu');
results.find('Annuler').activate();
stale.activate();
check(!launches, 'cancelled restart');
results.find('Calculator').activate();
results.find('Relancer Steam et ouvrir le jeu…').activate();
const confirm = results.find('Quitter Steam et lancer le jeu');"""))

    def test_isolated_application(self):
        for app in ("org.gnome.Calculator.desktop", "editor.desktop", "steam_app_49520.desktop"):
            with self.subTest(app=app):
                self.run_menu(SCENARIO + "rights.push('app.isolated');" +
                              LAUNCH.replace("org.gnome.Calculator.desktop", app)
                              .replace("auto,current", "auto,app-isolated")
                              .replace("const confirm = results.find('Lancer avec Waypipe');",
                                       "const confirm = results.find('Lancer dans un bureau isolé');")
                              .replace("results.find('Lancer avec Waypipe').activate();",
                                       "results.find('Lancer dans un bureau isolé').activate();"))

    def test_app_isolation_requires_current_capability(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0]
        self.run_menu(SCENARIO + "rights.push('game.isolated');" + setup + """
check(!results.find('Lancer dans un bureau isolé'), 'game capability granted app isolation');
check(results.find('Bureau isolé indisponible') && results.find('Lancer avec Waypipe'), 'lost direct launch');
""")
        self.run_menu(SCENARIO + "rights.push('app.isolated');" + setup.replace(", 'game.modes'", "") + """
const item = results.find('Lancer dans un bureau isolé');
check(!results.find('Relancer Steam') && !results.find('Windows (Super)'), 'game controls in generic app');
rights.splice(rights.indexOf('app.isolated'), 1);
item.activate();
check(!launches, 'stale app isolation');
""")

    def test_dynamic_game_eligibility(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0]
        self.run_menu(SCENARIO + "rights.push('game.app:org.gnome.Calculator.desktop');" + setup + """
check(results.find('Relancer Steam'), 'declared game ignored');
""")
        self.run_menu(SCENARIO + setup.replace("org.gnome.Calculator.desktop", "steam_app_999.desktop")
                      .replace("'Calculator'", "'Borderlands 2'") + """
check(!results.find('Relancer Steam') && !results.find('sans MangoHud'), 'title inferred as game');
""")

    def test_extension_contains_no_reference_machine_or_game_literals(self):
        root = Path(__file__).resolve().parents[1] / "extension"
        for path in sorted(root.rglob("*")):
            if path.suffix in {".js", ".po", ".xml", ".json"}:
                with self.subTest(file=path.name):
                    self.assertIsNone(re.search(r"(?i)\b(?:acer|dell|codex)\b|borderlands|49520|/home/[^/]+/|192\.168\.250\.", path.read_text()))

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

    def test_game_modes(self):
        for target, action in (("game-720p", "Lancer en fenêtre 1280 × 720 sans MangoHud"),
                               ("game-isolated", "Plein écran isolé sur un moniteur sans MangoHud")):
            with self.subTest(target=target):
                self.run_menu(SCENARIO + "shell.screens = {mixedScale: true}; rights.push('game.isolated');" +
                              LAUNCH.replace("org.gnome.Calculator.desktop", "steam_app_49520.desktop")
                              .replace("auto,current", "auto," + target)
                              .replace("const confirm = results.find('Lancer avec Waypipe');",
                                       "check(!results.find('Lancer en plein écran 1920'), 'unsafe direct launch');"
                                       "check(results.find('Quittez le jeu et Steam'), 'missing restart warning');"
                                       "check(results.find('Plein écran isolé sur un moniteur sans MangoHud'), 'isolated profile');"
                                       "const confirm = results.find('" + action + "');")
                              .replace("results.find('Lancer avec Waypipe').activate();",
                                       "results.find('" + action + "').activate();"))

    def test_isolated_game_needs_current_local_capability(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0].replace(
            "org.gnome.Calculator.desktop", "steam_app_49520.desktop")
        self.run_menu(SCENARIO + setup + """
check(!results.find('Plein écran isolé sur un moniteur sans MangoHud'), 'missing KWin');
check(!results.find('Windows (Super)'), 'misleading hint without isolated mode');
check(!results.find('Lancer en plein écran 1920'), 'unsafe direct fallback');
check(results.find('Plein écran isolé indisponible'), 'missing dependency warning');
check(results.find('Lancer en fenêtre 1280 × 720 sans MangoHud'), 'lost windowed fallback');
""")
        for right in ('game.isolated', 'game.modes', 'game.app:steam_app_49520.desktop'):
            with self.subTest(right=right):
                self.run_menu(SCENARIO + "rights.push('game.isolated');" + setup + """
const item = results.find('Plein écran isolé sur un moniteur sans MangoHud');
const hint = results.find('Windows (Super)');
check(hint && hint.label.text.includes('caméra') && hint.label.text.includes('libérer la souris') &&
      hint.label.text.includes('cliquez dans le jeu') && !results.find('Ctrl droit'),
      'missing camera capture and release instructions');
check(results.items.indexOf(hint) + 1 === results.items.indexOf(item), 'hint must precede launch');
rights.splice(rights.indexOf('""" + right + """'), 1);
item.activate();
check(!launches, 'stale isolated mode was launched');
""")

    def test_legacy_game_modes(self):
        setup = LAUNCH.split("check(results.find('Waypipe")[0].replace(
            "org.gnome.Calculator.desktop", "steam_app_49520.desktop")
        self.run_menu(SCENARIO + setup.replace(", 'game.modes'", "") + """
check(results.find('compagnon local') && results.find('Lancer avec Waypipe'), 'legacy fallback');
check(!results.find('Relancer Steam') && !results.find('sans MangoHud'), 'unsafe legacy action');
""")
        for action in ("Lancer en fenêtre", "Quitter Steam et lancer le jeu",
                       "Quitter Steam et essayer sans MangoHud"):
            with self.subTest(action=action):
                self.run_menu(SCENARIO + setup + """
const action = '""" + action + """';
if (action.startsWith('Quitter'))
    results.find('Relancer Steam et ouvrir le jeu…').activate();
rights.splice(rights.indexOf('game.modes'), 1);
results.find(action).activate();
check(!launches && results.find('compagnon local'), 'legacy companion after menu open');
""")

    def test_restores_saved_mode(self):
        self.run_menu(SCENARIO.replace("let enabled = false;", "let enabled = true;") + """
check(shell.imported.find('Beta').label.text.includes('actif'), 'mode lost on startup');
check(enabled && sent === 1, 'unexpected activation on startup');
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
            module.write_text(STUBS + tiling + hybrid + (source.parent / "errors.js").read_text() + code + DRAIN + scenario)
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
class IsolatedPointer {destroy(){}}
class Corner {start(){} destroy(){}}
class DisplayLink {sync(){} draw(){} destroy(){}}
class Screens {item = {menu: new Menu()}; refresh() {} destroy() {}}
class Activities {draw() {} clear() {} destroy() {}}
const Main = {extensionManager: {connect(){return 1;}, lookup(){return null;}, disconnect(){}}, notify: (_title, message) => notifications.push(message)};
class Extension {}
class WorkspaceBridge {}
let vanish;
Main.panel = {addToStatusArea() {}};
const PanelMenu = {Button: class {menu = new Menu(); add_child() {}}};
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
        toggle() { this.state = !this.state; this.toggled(this, this.state); }
    },
    PopupSubMenuMenuItem: class extends Item {menu = new Menu();},
    PopupMenuSection: Menu,
};
"""


SCENARIO = """
function check(value, msg) { if (!value) throw new Error(msg); }
const shell = new Computers();
let enabled = false;
shell.getSettings = () => ({get_boolean: () => enabled, set_boolean: (_, v) => enabled = v});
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

LAUNCH = """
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
check(results.find('Lancer avec Waypipe'), 'generic consent missing');
results.find('Annuler').activate();
results.find('Calculator').activate();
check(results.find('Waypipe · lan'), 'missing route');
results.find('Annuler').activate();
check(!launches, 'cancel launched');
results.find('Calculator').activate();
const confirm = results.find('Lancer avec Waypipe');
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
results.find('Lancer avec Waypipe').activate();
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
shell.mode.toggle();
check(enabled && listed === initial + 1, 'single toggle must import');
check(shell.imported.find('Alpha') && shell.imported.find('Beta').label.text.includes('actif'),
    'missing remote cards');
shell.refresh();
check(listed === initial + 1, 'duplicate import');
shell.imported.find('Alpha').activate();
results = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(sent === 1 && results.find('Annuler'), 'import must not activate');
shell.mode.toggle();
check(!enabled && !shell.imported.items.length && !shell.auto.entries.size, 'toggle off');
rights.splice(rights.indexOf('workspace.activate'), 1);
shell.mode.toggle();
check(!shell.imported.find('Alpha').action && shell.imported.find('Lecture seule'), 'read-only');
vanish();
check(!shell.imported.items.length, 'stale cards after service loss');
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
