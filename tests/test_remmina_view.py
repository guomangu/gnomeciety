"""Local RDP target selection without opening a viewer or connecting."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dd import backend, core


class ViewTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "remmina").mkdir()
        self.profile = root / "remmina" / "test profile.remmina"
        self.profile.write_text("[remmina]\nprotocol=RDP\nserver=10.2.3.4:3390\n")
        self.host = dict(permissions=["view.open"], address="10.2.3.4", validated_source="desk")
        self.enterContext(patch.object(core, "hosts", return_value={"pc": self.host}))
        self.enterContext(patch("dd.display_link.GLib.get_user_data_dir", return_value=str(root)))
        self.which = self.enterContext(patch("shutil.which", return_value="/usr/bin/remmina"))
        self.route = self.enterContext(patch.object(backend, "_route"))
        self.launch = self.enterContext(patch.object(backend, "_start"))

    def view(self, source=""):
        return backend.call("pc", dict(v=1, op="view.open", id="v", mode="remmina-target", source=source))

    def test_connect_only_with_matching_source(self):
        for source in ("", "different"):
            self.assertNotIn("viewId", self.view(source))
            self.launch.assert_called_with(["/usr/bin/remmina", "--edit", str(self.profile)])
        self.assertTrue(self.view("desk")["viewId"].startswith("external-"))
        self.launch.assert_called_with(["/usr/bin/remmina", "--connect", str(self.profile)])
        self.assertEqual(self.route.call_count, 3)

    def test_missing_profile_only_prepares_form(self):
        self.profile.unlink()
        self.assertEqual(self.view("desk")["state"], "PROFILE_OPENED")
        self.launch.assert_called_once_with(["/usr/bin/remmina", "--new", "--protocol=RDP", "--server=10.2.3.4"])

    def test_ambiguity_unavailable_and_denied(self):
        self.profile.with_name("second.remmina").write_text(self.profile.read_text())
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_PROFILE"):
            self.view("desk")
        self.which.return_value = None
        with self.assertRaisesRegex(ValueError, "REMMINA_MISSING"):
            self.view()
        self.host["wan_enabled"] = True
        with self.assertRaisesRegex(ValueError, "DENIED"):
            self.view("desk")
        self.host.update(wan_enabled=False, permissions=[])
        with self.assertRaisesRegex(ValueError, "DENIED"):
            self.view()
        self.launch.assert_not_called()
