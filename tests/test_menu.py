"""Run the shipped menu logic in GJS without a graphical session or a bus."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class MenuTests(unittest.TestCase):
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

    def test_panel_return(self):
        self.run_menu(SCENARIO + """
check(shell.returnLabel.visible && shell.returnLabel.text.includes('acer'), 'missing shortcut');
shell.shortcuts.items[0].activate();
const prompt = shell.list.items[0].menu.items.find(row => row instanceof Menu);
check(prompt.find('Annuler') && sent === 1, 'panel skipped consent');
vanish();
check(!shell.returnLabel.visible && !shell.shortcuts.items.length, 'stale shortcut');
""")

    def test_hybrid(self):
        self.run_menu(SCENARIO + HYBRID)

    def test_launch(self):
        self.run_menu(SCENARIO + LAUNCH)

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
            module.write_text(STUBS + hybrid + code + scenario)
            result = subprocess.run(["gjs", "-m", module], capture_output=True,
                                    timeout=5, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


STUBS = """
import GLib from 'gi://GLib';
const _ = text => text;
const GObject = {registerClass: klass => klass};
const notifications = [];
const Main = {notify: (_title, message) => notifications.push(message)};
class Extension {}
class WorkspaceBridge {}
let vanish;
Main.panel = {addToStatusArea() {}};
const PanelMenu = {Button: class {menu = new Menu(); add_child() {}}};
const Clutter = {ActorAlign: {CENTER: 0}};
const St = {Icon: class {}, Label: class {}, BoxLayout: class {add_child() {}}};
const Gio = {
    Cancellable: class {cancel() {} is_cancelled() {return false;}},
    DBus: {session: {signal_subscribe() {}}},
    DBusSignalFlags: {}, BusType: {}, BusNameWatcherFlags: {},
    bus_watch_name(type, name, flags, appeared, lost) { vanish = lost; },
};
class Item {
    constructor(...args) { this._init(...args); }
    _init(text) { this.label = {text}; }
    grab_key_focus() {}
}
class Menu {
    open() {}
    connect() {}
    items = [];
    addMenuItem(item) { this.items.push(item); }
    addAction(text, action) { this.items.push({action, label: {text}}); }
    removeAll() { this.items = []; }
    find(text) { return this.items.find(item => item.label?.text.includes(text)); }
}
const PopupMenu = {
    PopupSeparatorMenuItem: Item,
    PopupMenuItem: Item,
    PopupSubMenuMenuItem: class extends Item {menu = new Menu();},
    PopupMenuSection: Menu,
};
"""


SCENARIO = """
function check(value, msg) { if (!value) throw new Error(msg); }
const shell = new Computers();
shell.getSettings = () => ({});
const rights = ['workspaces.list', 'catalog.list', 'route:lan'];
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
menu.find('Bureaux hybrides').activate();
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
rights.push('app.prepare');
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
check(!results.find('Unknown').action, 'unsupported launcher');
results.find('Calculator').activate();
check(results.find('Waypipe · lan'), 'missing route');
results.find('Annuler').activate();
check(!launches, 'cancel launched');
results.find('Calculator').activate();
const confirm = results.find('Lancer avec Waypipe');
confirm.activate();
confirm.activate();
check(launches === 1, 'repeated launch');
shell.finish('launch', 'DONE', 'START_REQUESTED');
check(notifications.at(-1).includes('Waypipe'), 'missing feedback');
menu.find('Applications').activate();
results.find('Calculator').activate();
rights.splice(rights.indexOf('app.prepare'), 1);
results.find('Lancer avec Waypipe').activate();
check(launches === 1, 'revoked permission');
"""
