"""Exercise game process detection without consulting the host's /proc."""
from pathlib import Path
import tempfile
import unittest

from dd.steam_probe import probe


class SteamProbe(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def process(self, comm, env=b"", exe=None, pid=100, state="S"):
        folder = self.root / str(pid)
        folder.mkdir()
        (folder / "comm").write_text(comm + "\n")
        (folder / "stat").write_text(f"{pid} ({comm}) {state} 1 1 1 0\n")
        (folder / "exe").symlink_to("/mock/bin/" + (exe or comm))
        (folder / "environ").write_bytes(env)
        return folder

    def test_proton_name_and_private_environment(self):
        self.process("Borderlands2.ex", b"PRIVATE=value\0SteamGameId=49520\0", "wine64")
        report = probe(self.root)
        self.assertEqual(report, {"game-executable": True, "game-session": True,
                                  "game-launcher": False})
        self.assertTrue(all(type(value) is bool for value in report.values()))

    def test_native_basename(self):
        self.process("render thread", exe="Borderlands2")
        self.assertIs(probe(self.root)["game-executable"], True)

    def test_launcher_bound_to_its_own_process(self):
        launcher = self.process("Launcher.exe", b"SteamAppId=495200\0")
        self.process("helper", b"SteamGameId=49520\0", pid=101)
        report = probe(self.root)
        self.assertIs(report["game-session"], True)
        self.assertIs(report["game-launcher"], False)
        self.assertIs(report["game-executable"], False)
        (launcher / "environ").write_bytes(b"SteamAppId=49520\0")
        self.assertIs(probe(self.root)["game-launcher"], True)

    def test_ignores_substrings_and_zombies(self):
        self.process("Borderlands20", b"SteamGameId=495201\0OtherSteamAppId=49520\0")
        self.process("Borderlands2", b"SteamAppId=49520\0", pid=101, state="Z")
        self.assertFalse(any(probe(self.root).values()))

    def test_unavailable_and_oversized_environment(self):
        folder = self.process("helper", b"x" * 65536 + b"\0SteamAppId=49520\0")
        self.assertFalse(probe(self.root).get("game-session"))
        (folder / "environ").unlink()
        self.assertNotIn("game-session", probe(self.root))
