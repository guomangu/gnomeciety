"""Run the actual asynchronous GJS probe with local replacement executables."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from dd import __version__


class PreferencesVersion(unittest.TestCase):
    def test_command_on_path(self):
        source = Path(__file__).resolve().parents[1] / "extension/machines.js"
        script = source.read_text().replace(
            "import {gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';",
            "const _ = message => message;")
        with tempfile.TemporaryDirectory() as temporary:
            module = Path(temporary) / "version.js"
            shutil.copy(source.parent / "errors.js", temporary)
            module.write_text(script + "\nprint(await localVersion());\n")
            binary = Path(temporary) / "distributed-desktops"
            for response, expected in [
                (None, "Commande distributed-desktops introuvable"),
                ("exit 2", "Ancienne interface sans option de version"),
                ("echo /private/path", "Version locale indisponible"),
                (f"echo distributed-desktops {__version__}", __version__),
            ]:
                with self.subTest(response=response):
                    if response:
                        binary.write_text('#!/bin/sh\n[ "$1" = "--version" ] || exit 1\n' +
                                          response + "\n")
                        binary.chmod(0o700)
                    output = subprocess.check_output(
                        [shutil.which("gjs"), "-m", module], text=True, timeout=5,
                        env=dict(os.environ, PATH=temporary, HOME=temporary,
                                 DBUS_SESSION_BUS_ADDRESS="disabled:"))
                    self.assertEqual(output.strip(), expected)

    def test_runtime_summary(self):
        path = Path(__file__).resolve().parents[1] / "extension/machines.js"
        code = path.read_text().split("function runtimeSummary", 1)[1].split("export function machines", 1)[0]
        script = "const _ = x=>x; function runtimeSummary" + code + """
for (const [status, expected] of [['ok','1.2.3'], ['legacy','jour'],
    ['version_mismatch','jour'], ['tiling_conflict','synchronisés'], ['unknown','indisponible']]) {
    const text = runtimeSummary({version:'1.2.3', delegated:true, status});
    if (!text.includes(expected) || (status === 'ok' && !text.includes('O-Tiling')))
        throw Error(status);
}
"""
        subprocess.run(["gjs", "-c", script], timeout=4, check=True)
