"""Run the shipped menu logic in GJS without a graphical session or a bus."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class MenuTests(unittest.TestCase):
    def test_workspace_consent(self):
        source = Path(__file__).resolve().parents[1] / "extension/extension.js"
        code = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "menu.js"
            module.write_text(STUBS + code + SCENARIO)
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
class Item {
    constructor(...args) { this._init(...args); }
    _init(text) { this.label = {text}; }
    grab_key_focus() {}
}
class Menu {
    items = [];
    addMenuItem(item) { this.items.push(item); }
    addAction(text, action) { this.items.push({action, label: {text}}); }
    removeAll() { this.items = []; }
    find(text) { return this.items.find(item => item.label?.text.includes(text)); }
}
const PopupMenu = {
    PopupMenuItem: Item,
    PopupSubMenuMenuItem: class extends Item {menu = new Menu();},
    PopupMenuSection: Menu,
};
"""


SCENARIO = """
function check(value, msg) { if (!value) throw new Error(msg); }
const shell = new Computers();
Object.assign(shell, {list: new Menu(), views: new Map(), status: {}, operations: new Map()});
const rights = ['workspaces.list', 'catalog.list'];
let sent = 0;
let listed = 0;
shell.call = (method, signature, args, reply) => {
    if (method === 'GetSnapshot')
        reply(1, [['acer', 'Acer', 'online', rights]]);
    else if (method === 'ListWorkspaces') {
        listed++;
        reply('session', 12 + sent, [['w1', 'Alpha', !sent, 2], ['w2', 'Beta', !!sent, 1]]);
    } else if (method === 'ListApps')
        reply([['calculator.desktop', 'Calculatrice']], '');
    else if (method === 'ActivateWorkspace') {
        check(args.slice(0, 4).join() === 'acer,session,w2,12', 'stale target');
        sent++;
        reply('op');
    } else {
        throw new Error(method);
    }
};
shell.refresh();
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
