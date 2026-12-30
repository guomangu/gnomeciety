"""Build the GNOME-specific engine from the pinned source and its Cargo.lock."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from lan_mouse import SOURCE, VERSION, verified


def build(vendor):
    archive = verified(vendor / 'lm.tar.gz', SOURCE)
    patch = Path(__file__).with_name('lan-mouse-portals.patch').resolve()
    with tempfile.TemporaryDirectory(dir=vendor) as tmp:
        with tarfile.open(archive) as source:
            source.extractall(tmp, filter='data')
        root = Path(tmp) / f'lan-mouse-{VERSION}'
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', patch], cwd=root, check=True)
        env = os.environ.copy()
        env.pop('CARGO_TARGET_DIR', None)
        subprocess.run(['cargo', 'build', '--locked', '--release', '--no-default-features',
                        '--features', 'libei_capture,libei_emulation'], cwd=root, env=env, check=True)
        binary = root / 'target/release/lan-mouse'
        shutil.copy2(binary, vendor / 'lan-mouse-dd')


if __name__ == '__main__':
    build(Path(sys.argv[1] if len(sys.argv) > 1 else 'build/lan-mouse').resolve())
