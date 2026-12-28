"""Drive both confirmations against a mutable, entirely local workspace model."""
import json
import os
import unittest
from unittest.mock import patch

from recette import roundtrip


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DD_SIMULATE="0"))
        self.route = "lan"
        self.session = "private-session"
        self.ids = ["private-origin", "private-destination", "private-other"]
        self.active = self.ids[0]
        self.revision = 1
        self.targets = []
        self.prompts = []
        self.reports = {}
        self.after_outward = lambda: None
        self.status = ("DONE", "")

    def invoke(self, method, signature, *args):
        if method == "GetSnapshot":
            grants = ["route:" + self.route, "workspaces.list", "workspace.activate"]
            return 1, [("pc", "PC", "online", grants)]
        if method == "ListWorkspaces":
            return self.session, self.revision, [
                (key, "private-label", key == self.active, 0) for key in self.ids]
        if method == "ActivateWorkspace":
            host, session, target, revision, request = args
            self.assertEqual((host, session, revision), ("pc", self.session, self.revision))
            self.assertIn(target, self.ids)
            self.targets.append(target)
            self.active = target
            self.revision += 1
            return ("private-operation",)
        if method == "Status":
            return self.status
        self.fail(method)

    def ask(self, host, route, before, target):
        self.prompts.append((host, route, before, target))
        return True

    def record(self, stage, report):
        self.assertNotIn("private-", json.dumps(report))
        self.assertNotIn("operation", report)
        self.assertIsInstance(report["ready"], bool)
        self.assertIsInstance(report["state"], str)
        self.reports[stage] = report
        if stage == "outward" and report["ready"]:
            self.after_outward()
            self.revision += 1

    def attempt(self, number=2):
        return roundtrip.run(self.invoke, "pc", number, self.ask, self.record)

    def test_confirm_each_direction(self):
        self.assertTrue(self.attempt())
        self.assertEqual(self.prompts, [("pc", "lan", 1, 2), ("pc", "lan", 2, 1)])
        self.assertEqual(self.targets, ["private-destination", "private-origin"])
        for stage in ("outward", "return"):
            self.assertEqual(self.reports[stage]["state"], "VERIFIED")
            self.assertTrue(self.reports[stage]["ready"])

    def test_auto_from_second_of_three(self):
        self.active = self.ids[1]
        self.assertTrue(self.attempt(None))
        self.assertEqual(self.prompts, [("pc", "lan", 2, 1), ("pc", "lan", 1, 2)])
        self.assertEqual(self.active, self.ids[1])

    def test_auto_first(self):
        self.assertTrue(self.attempt(None))
        self.assertEqual(self.prompts[0][2:], (1, 2))

    def test_auto_single(self):
        self.ids = self.ids[:1]
        self.assertFalse(self.attempt(None))
        self.assertEqual(self.reports["outward"]["state"], "NO_ALTERNATIVE")
        self.assertFalse(self.prompts or self.targets)

    def test_already_active(self):
        self.assertFalse(self.attempt(1))
        self.assertEqual(self.reports["outward"]["state"], "ALREADY_ACTIVE")
        self.assertFalse(self.targets)
        self.assertFalse(self.prompts)

    def test_return_tracks_identity(self):
        self.after_outward = self.ids.reverse
        self.assertTrue(self.attempt())
        self.assertEqual(self.prompts[-1], ("pc", "lan", 2, 3))
        self.assertEqual(self.targets, ["private-destination", "private-origin"])

    def check_return_refused(self):
        self.assertFalse(self.attempt())
        self.assertEqual(self.targets, ["private-destination"])
        self.assertFalse(self.reports["return"]["ready"])

    def test_session_replaced(self):
        self.after_outward = lambda: setattr(self, "session", "private-new")
        self.check_return_refused()

    def test_origin_removed(self):
        self.after_outward = lambda: self.ids.pop(0)
        self.check_return_refused()

    def test_another_workspace_active(self):
        self.after_outward = lambda: setattr(self, "active", self.ids[2])
        self.check_return_refused()

    def test_route_changes_during_confirmation(self):
        def change_route(*args):
            self.route = "wan"
            return True

        self.ask = change_route
        self.assertFalse(self.attempt())
        self.assertFalse(self.targets)

    def test_unknown_result_never_retried(self):
        self.status = ("FAILED", "UNKNOWN_OUTCOME")
        self.assertFalse(self.attempt())
        self.assertEqual(self.targets, ["private-destination"])
        self.assertNotIn("return", self.reports)

    def test_decline_return(self):
        self.ask = lambda *_: not self.targets
        self.check_return_refused()
        self.assertEqual(self.reports["return"]["state"], "CANCELLED")

    def test_changed_target_during_return_prompt(self):
        def confirm(*args):
            if self.targets:
                self.ids.reverse()
                self.revision += 1
            return True

        self.ask = confirm
        self.check_return_refused()
        self.assertEqual(self.reports["return"]["state"], "STALE_WORKSPACE")
