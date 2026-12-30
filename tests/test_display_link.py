"""Authenticated reverse display request. No external peer or profile is opened."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dd import core, backend, display_link as link


class Display(unittest.TestCase):
    q = dict(v=1, op="display.connect", id="one")

    def test_eis_abort_is_distinct_from_normal_disconnect(self):
        with patch("dd.display_link.subprocess.run") as run:
            run.return_value.stdout = b"EIS: Client error: socket disconnected"
            self.assertFalse(link.eis_crashed())
            run.return_value.stdout = b"gnome-shell: eis_seat_destroy: device list not empty"
            self.assertTrue(link.eis_crashed())
            run.side_effect = subprocess.TimeoutExpired("journalctl", 2)
            self.assertFalse(link.eis_crashed())

    def test_crash_guard_precedes_connection_and_password_sync(self):
        from dd import cli
        args = cli.parser().parse_args(["extend-display", "pc", "--sync-rdp"])
        with patch.object(link, "eis_crashed", return_value=True), patch.object(link, "request") as send:
            self.assertEqual(cli.run(args), {"state": "EIS_CRASH"})
            send.assert_not_called()

    def test_no_network_target_in_request(self):
        with self.assertRaises(ValueError):
            core.validate(dict(self.q, address="10.0.0.1"))
        with patch("dd.core.peer_permissions", return_value=["catalog.list"]):
            with self.assertRaisesRegex(ValueError, "DENIED"):
                backend._dispatch(self.q)
        for host in (dict(permissions=["catalog.list"]),
                     dict(permissions=["workspaces.list"], wan_enabled=True),
                     dict(permissions=["workspaces.list"], simulated=True)):
            with patch("dd.core.hosts", return_value={"pc": host}):
                with self.assertRaisesRegex(ValueError, "DENIED"):
                    link.request("pc")

    def test_bound_to_ssh_address_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_RUNTIME_DIR=tmp,
                DD_PEER_ID="dell", SSH_CONNECTION="10.1.2.3 12345 10.1.2.4 22"), \
                patch("dd.core.peer_permissions", return_value=["workspaces.list"]), \
                patch("dd.backend._session_bus") as bus:
            bus.return_value.call_sync.return_value.unpack.return_value = ("WAITING",)
            for _ in range(2):
                self.assertEqual(backend._dispatch(self.q), {"state": "WAITING"})
            bus.return_value.call_sync.assert_called_once()
            args = bus.return_value.call_sync.call_args.args
            self.assertEqual(args[3], "ConnectDisplay")
            self.assertEqual(args[4].unpack(), ("dell", "10.1.2.3"))
            os.environ["SSH_CONNECTION"] = "8.8.8.8 12345 10.1.2.4 22"
            with self.assertRaisesRegex(ValueError, "DENIED"):
                link.receive()

    def test_matching_profile_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for invalid in ("localhost", "127.0.0.1", "8.8.8.8", "10.0.0.1;cmd"):
                with self.assertRaises(ValueError):
                    link.destination(invalid, root)
            profile = "[remmina]\nprotocol=RDP\nserver=10.0.0.1:3389\n"
            (root / "a.remmina").write_text(profile)
            self.assertEqual(link.destination("10.0.0.2", root), "rdp://10.0.0.2")
            self.assertEqual(link.destination("10.0.0.1", root), str(root / "a.remmina"))
            (root / "b.remmina").write_text(profile)
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_PROFILE"):
                link.destination("10.0.0.1", root)

    def test_consent(self):
        source = Path(__file__).resolve().parents[1] / "extension/displayLink.js"
        body = "\n".join(line for line in source.read_text().splitlines() if not line.startswith("import "))
        test = """
const _ = text=>text;
const GLib = {timeout_add_seconds:()=>1, Source:{remove(){}}};
class Menu {
    items=[];
    addMenuItem(row){this.items.push(row)}
    removeAll(){this.items=[]}
}
const PopupMenu={PopupMenuSection:Menu};
class Action {constructor(label, fn){this.fn=fn;this.label={text:label}} add_style_class_name(){}}
let keys=[], calls=0;
const shell = {screens:{item:{menu:new Menu()}},bridge:{_check(){}},
    settings:{connect(){},disconnect(){},get_strv:()=>keys,set_strv:(_,v)=>{keys=v;return true}}};
const link = new DisplayLink(shell,new Menu(), Action);
link.launch = ()=>calls++;
function check(ok){if(!ok)throw Error('consent')}
const hostMenu = new Menu();
link.sync([['acer','Acer','online',['route:lan','workspaces.list']]]);
link.addHost(hostMenu,'acer');
link.addHost(hostMenu,'other');
check(!link.quick.items.length && hostMenu.items.length === 1 && hostMenu.items[0].visible);
shell.screens.virtual = true;
link.draw();
check(!hostMenu.items[0].visible);
shell.screens.virtual = false;
link.sync([]);
check(link.receive('dell','10.0.0.1')==='WAITING' && !calls);
check(link.receive('other','10.0.0.2')==='BUSY');
link.quick.items[1].fn();
check(!keys.length && !calls);
link.receive('dell','10.0.0.1');
link.quick.items[0].fn();
check(keys.length===1 && calls===1);
check(link.receive('dell','10.0.0.1')==='START_REQUESTED' && calls===2);
check(link.receive('dell','10.0.0.2')==='WAITING' && calls===2);
link.clear();
link.access.items[0].fn();
check(!keys.length && link.receive('dell','10.0.0.1')==='WAITING');
link.destroy();
"""
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "consent.js"
            script.write_text(body + test)
            subprocess.run(["gjs", "-m", script], check=True, timeout=4)
