"""Stage the unmodified upstream release and its matching source in the private RPM."""
import hashlib
from pathlib import Path
import platform
import shutil
import tarfile

VERSION = '0.12.0'
BINARY = '8dabc57f8e0de8776ba82145db4e13b244739c831c6822d46e429d16a78099ba'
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
    binary = verified(vendor / 'lan-mouse', BINARY)
    source = verified(vendor / 'lm.tar.gz', SOURCE)
    shutil.copyfile(binary, target / 'lan-mouse')
    (target / 'lan-mouse').chmod(0o755)
    shutil.copyfile(source, docs / f'lan-mouse-{VERSION}.tar.gz')
    with tarfile.open(source, 'r:gz') as tar:
        text = tar.extractfile(f'lan-mouse-{VERSION}/LICENSE').read()
        (licenses / 'Lan-Mouse-COPYING').write_bytes(text)


if __name__ == '__main__':
    import sys
    stage(Path('build/usr'), Path(sys.argv[1]))
