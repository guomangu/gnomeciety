"""Verify the actual RPM payload and the command selected by PATH independently."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dd import __version__ as VERSION

NAME = "distributed-desktops"
SYSTEM = Path("/usr/bin") / NAME
RPM = "/usr/bin/rpm"


def output(*args, **kwargs):
    result = subprocess.run(args, capture_output=True, text=True, timeout=15, **kwargs)
    return result.stdout.strip() if not result.returncode else ""


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def cli(binary):
    with tempfile.TemporaryDirectory() as home:
        env = dict(HOME=home, XDG_CONFIG_HOME=home, XDG_RUNTIME_DIR=home,
                   PATH="/usr/bin:/bin", LC_ALL="C.UTF-8")
        require(output(binary, "--version", env=env) == f"{NAME} {VERSION}",
                f"Version CLI incorrecte pour {binary}")
        for action in ("workspace-access", "switch", "identity", "pair", "trust", "waypipe-check"):
            help_text = output(binary, action, "--help", env=env)
            require(f"{NAME} {action}" in help_text, f"Commande absente : {action}")


def extension_id():
    return json.loads((ROOT / "extension/metadata.json").read_text())["uuid"]


def check_user_extensions():
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "gnome-shell"
    for sub in ("extensions", "extension-updates"):
        path = data / sub / extension_id()
        require(not path.exists() and not path.is_symlink(),
                f"Copie utilisateur prioritaire dans {path}. Sauvegarder cette copie hors de GNOME Shell "
                "puis rouvrir la session. Voir README.fr.md.")


def extension(root):
    uuid = extension_id()
    folder = root / "usr/share/gnome-shell/extensions" / uuid
    for name in ("retiredDisplay.js", "parkWindows.js", "tilingGuard.js", "tilingTopology.js", "virtualPanel.js", "chatWindowScale.js",
                 "displayResume.js", "sessionRestore.js", "layoutMemory.js", "displayLink.js",
                 "inputShare.js", "tiling.js", "importedWindows.js", "extension.js", "gamePointer.js", "isolatedPointer.js", "isolatedBounds.js", "isolatedScale.js", "bridge.js"):
        file = folder / name
        require(file.is_file() and file.resolve().is_relative_to(root) and file.stat().st_size,
                f"Module GNOME absent ou invalide ({name}).")
    require(not (folder / "gameFullscreen.js").exists(), "Ancien découpage du jeu encore présent.")
    for name in ("waypipe_restore.py", "waypipe_sessions.py", "display_link.py",
                 "native_pointer.py", "game_isolation.py", "game_geometry.py", "window_share.py", "input_engine.py", "input_share.py", "input_power.py", "input_profiles.py", "input_layout.py"):
        helper = root / "usr/libexec" / NAME / "dd" / name
        require(helper.is_file() and helper.resolve().is_relative_to(root) and helper.stat().st_size,
                f"Module du compagnon absent ou invalide ({name}).")
    plugin = root / "usr/libexec" / NAME / "private-qt/kwin/plugins/ddpointer.so"
    require(plugin.is_file() and not plugin.is_symlink() and plugin.read_bytes()[:4] == b"\x7fELF",
            "Module natif de capture absent du RPM.")
    bridge = (folder / "bridge.js").read_text(encoding="utf-8")
    require(f"const RUNTIME_VERSION = '{VERSION}';" in bridge.splitlines(),
            f"Le pont GNOME ne correspond pas à la version {VERSION}.")


def installed():
    selected = shutil.which(NAME)
    version = output(RPM, "-q", "--qf", "%{VERSION}", NAME)
    print(f"Version attendue {VERSION} · RPM {version or 'absent'} · commande {selected or 'absente'}",
          flush=True)
    require(version == VERSION, "Le RPM installé diffère du dépôt. Vérifier la transaction DNF.")
    require(selected and SYSTEM.is_file() and os.path.samefile(selected, SYSTEM),
            "La commande du PATH ne correspond pas à /usr/bin/distributed-desktops.")
    check_user_extensions()
    extension(Path("/"))
    cli(SYSTEM)
    print("Version du RPM et commandes système vérifiées.")


def validate(path):
    require(path.is_file() and not path.is_symlink(), "RPM local absent. Utiliser make package.")
    meta = output(RPM, "-qp", "--qf", "%{NAME} %{VERSION} %{ARCH}", path)
    require(meta == f"{NAME} {VERSION} {os.uname().machine}", "Nom, version ou architecture incorrects.")
    with (ROOT / "Cargo.toml").open("rb") as src:
        require(tomllib.load(src)["package"]["version"] == VERSION, "Versions Cargo et CLI différentes.")


def archive(path):
    # Only called for the RPM just built in this checkout.
    validate(path)
    requirements = set(output(RPM, "-qp", "--requires", path).splitlines())
    require({"remmina", "remmina-plugins-rdp"} <= requirements, "Remmina et son module RDP sont requis.")
    require("remmina" not in output(RPM, "-qp", "--suggests", path).splitlines(),
            "Remmina est obligatoire.")
    obsolete = output(RPM, "-qp", "--obsoletes", path).splitlines()
    require(f"{NAME}-companion < 0.12.24-1" in obsolete, "Migration de l’ancien paquet absente.")
    with tempfile.TemporaryDirectory() as home:
        root = Path(home)
        payload = subprocess.check_output(["rpm2cpio", path], timeout=20)
        subprocess.run(["cpio", "-id", "--quiet", "--no-absolute-filenames"], input=payload,
                       cwd=root, timeout=20, check=True)
        binary = root / "usr/bin" / NAME
        require(binary.resolve().is_relative_to(root), "Lien du paquet hors du dossier extrait.")
        extension(root)
        lib = root / "usr/libexec" / NAME
        import lan_mouse
        motor = lan_mouse.verified(lib / "lan-mouse", lan_mouse.BINARY)
        lan_mouse.verified(root / "usr/share/doc" / NAME / f"lan-mouse-{lan_mouse.VERSION}.tar.gz",
                           lan_mouse.SOURCE)
        for name in ('lan-mouse-portals.patch', 'build_lan_mouse.py', 'lan_mouse.py'):
            require((root / 'usr/share/doc' / NAME / name).read_bytes() == Path(__file__).with_name(name).read_bytes(),
                    'Sources du moteur incomplètes.')
        require(output(motor, '-V').startswith('lan-mouse ' + lan_mouse.VERSION), "Moteur indisponible.")
        require(not (lib / "schemas").exists(), "Schéma privé dupliqué.")
        subprocess.run([sys.executable, "-c",
                        "from dd.shell_settings import settings; assert settings() is not None"],
                       cwd=lib, env=dict(PATH="/usr/bin:/bin", GSETTINGS_BACKEND="memory"),
                       timeout=10, check=True)
        for rel in ("usr/lib/systemd/user/distributed-desktops.service",
                    "usr/share/applications/org.example.DistributedDesktops1.Codex.desktop",
                    "usr/share/dbus-1/services/org.example.DistributedDesktops1.service",
                    "usr/bin/distributed-desktops-pair", "usr/libexec/distributed-desktops/dd-preflight"):
            require((root / rel).is_file(), f"Composant manquant dans le RPM ({rel}).")
        cli(binary)
        require((root / "usr/libexec" / NAME / "dd/switch.py").is_file(), "Module switch absent.")
    print("Archive RPM extraite et commandes testées.")


def install(path):
    manifest = path.parent / "SHA256SUMS"
    require(manifest.is_file() and path.is_file(), "Archive ou manifeste absent. Utiliser make package.")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    require(f"{digest}  {path.name}" in manifest.read_text().splitlines(),
            "Empreinte du RPM incorrecte. Installation interrompue.")
    validate(path)
    print(f"Installation du RPM local non signé {path.name} ({digest})", flush=True)
    options = [] if os.environ.get("DD_DNF_ONLINE") == "1" else ["--disablerepo=*"]
    subprocess.run(["sudo", "dnf", *options, "install", str(path)], check=True)
    installed()


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["installed"]:
            installed()
        elif len(sys.argv) == 3 and sys.argv[1] in ("archive", "install"):
            path = Path(sys.argv[2]).absolute()
            if sys.argv[1] == "install":
                install(path)
            else:
                archive(path)
        else:
            raise SystemExit("Utiliser make package, make check-rpm ou make install-rpm.")
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Contrôle interrompu : {error}") from None
