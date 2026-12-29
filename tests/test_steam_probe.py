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
                                  "game-launcher": False, "game-helper": False})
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
        self.assertIs(report["game-helper"], True)
        (launcher / "environ").write_bytes(b"SteamAppId=49520\0")
        self.assertIs(probe(self.root)["game-launcher"], True)

    def test_ignores_substrings_and_zombies(self):
        self.process("Borderlands20", b"SteamGameId=495201\0OtherSteamAppId=49520\0")
        self.process("Borderlands2", b"SteamAppId=49520\0", pid=101, state="Z")
        self.assertFalse(any(probe(self.root).values()))

    def test_unavailable_and_oversized_environment(self):
        folder = self.process("helper", b"x" * 65536 + b"\0SteamAppId=49520\0")
        self.assertNotIn("game-session", probe(self.root))
        (folder / "environ").unlink()
        self.assertNotIn("game-session", probe(self.root))

    def test_helper_with_unreadable_sibling(self):
        (self.process("unrelated") / "environ").unlink()
        self.assertNotIn("game-helper", probe(self.root))
        self.process("auxiliary", b"SteamAppId=49520\0PRIVATE=value\0", pid=101)
        self.assertEqual(probe(self.root), {"game-session": True, "game-helper": True,
                                           "game-launcher": False, "game-executable": False})

    def test_wine_program_only_when_linked_and_first_argument(self):
        folder = self.process("wine64")
        game = b"C:\\private\\Bin\\Borderlands2.EXE\0"
        (folder / "cmdline").write_bytes(game)
        self.assertIs(probe(self.root)["game-executable"], False)
        (folder / "environ").write_bytes(b"SteamAppId=49520\0")
        (folder / "cmdline").write_bytes(b"other.exe\0" + game)
        self.assertIs(probe(self.root)["game-executable"], False)
        (folder / "cmdline").write_bytes(game + b"private_argument\0")
        self.assertEqual(probe(self.root), {"game-session": True, "game-helper": False,
                                           "game-launcher": False, "game-executable": True})

    def test_guard_for_other_steam_games_is_local_only(self):
        folder = self.process("other", b"SteamGameId=321\0")
        self.assertFalse(probe(self.root)["game-session"])
        self.assertTrue(probe(self.root, any_app=True)["game-session"])
        (folder / "environ").write_bytes(b"SteamAppId=0\0NotSteamGameId=321\0")
        self.assertFalse(probe(self.root, any_app=True)["game-session"])
