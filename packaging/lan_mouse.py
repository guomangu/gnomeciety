"""Stage the GNOME build, upstream source and local portal changes in the private RPM."""
import hashlib
from pathlib import Path
import platform
import shutil
import tarfile

VERSION = '0.12.0'
BINARY = '76157018f2a4c5cda39f94ca0c35306aebb4841d0fe1b47be07e022a5408426d'
SOURCE = 'c18e9156ea01fd33de4ae442888d077961f968b591999c251ffe5192cdb76ddc'


def verified(path, digest):
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f'Fichier absent ou empreinte incorrecte ({path}). Voir packaging/README.md.')
    return path


def stage(root, vendor):
    if platform.machine() != 'x86_64':
        raise SystemExit('La version privée avec Lan Mouse cible Linux x86_64.')
    target = root / 'libexec/distributed-desktops'
    docs = root / 'share/doc/distributed-desktops'
    licenses = root / 'share/licenses/distributed-desktops'
    docs.mkdir(parents=True, exist_ok=True)
    licenses.mkdir(parents=True, exist_ok=True)
    binary = verified(vendor / 'lan-mouse-dd', BINARY)
    source = verified(vendor / 'lm.tar.gz', SOURCE)
    shutil.copyfile(binary, target / 'lan-mouse')
    (target / 'lan-mouse').chmod(0o755)
    shutil.copyfile(source, docs / f'lan-mouse-{VERSION}.tar.gz')
    for name in ('lan-mouse-portals.patch', 'build_lan_mouse.py', 'lan_mouse.py'):
        shutil.copyfile(Path(__file__).with_name(name), docs / name)
    with tarfile.open(source, 'r:gz') as tar:
        text = tar.extractfile(f'lan-mouse-{VERSION}/LICENSE').read()
        (licenses / 'Lan-Mouse-COPYING').write_bytes(text)


if __name__ == '__main__':
    import sys
    stage(Path('build/usr'), Path(sys.argv[1]))
