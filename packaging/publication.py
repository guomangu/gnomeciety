"""Offline checks on the project's own GNOME archive. Never upload anything."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

# Detect known fixtures in source, translated strings and schemas, including
# obsolete msgids that can remain in an otherwise clean translation catalog.
FIXTURES = re.compile(
    rb"\b(?:acer|dell|codex|borderlands|49520)\b|steam_app_49520|/home/[^/\s]+/"
    rb"|(?<![\d.])(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))"
    rb"\.\d{1,3}\.\d{1,3}(?![\d.])", re.I)
ALLOWED = re.compile(
    r"(?:[\w-]+\.js|metadata\.json|stylesheet\.css|schemas/[\w.-]+\.gschema\.xml"
    r"|locale/[\w@.-]+/LC_MESSAGES/[\w.-]+\.mo|LICENSE|COPYING)")


def audit(archive, *, public):
    issues = []
    with ZipFile(archive) as package:
        names = package.namelist()
        if len(names) != len(set(names)):
            issues.append("Entrées dupliquées")
        for required in ("metadata.json", "extension.js"):
            if required not in names:
                issues.append(f"Fichier absent : {required}")
        for item in package.infolist():
            name = item.filename
            if not ALLOWED.fullmatch(name) or (item.external_attr >> 16) & 0o170000 == 0o120000:
                issues.append(f"Entrée inattendue : {name!r}")
                continue
            data = package.read(item)
            if not data.strip():
                issues.append(f"Fichier vide : {name}")
            if name.endswith(".js"):
                for module in re.findall(rb"""\bfrom\s+['"]\./([\w.-]+\.js)['"]""", data):
                    if module.decode("ascii") not in names:
                        issues.append(f"Import local absent dans {name} : {module.decode('ascii')}")
            if FIXTURES.search(data):
                issues.append(f"Donnée de recette ou chemin personnel dans {name}")
            if public and b"org.example.DistributedDesktops" in data:
                issues.append(f"Identité D-Bus provisoire dans {name}")
            if name == "metadata.json":
                meta = json.loads(data)
                if not isinstance(meta, dict):
                    issues.append("Métadonnées invalides")
                    continue
                for key in ("uuid", "name", "description", "settings-schema", "gettext-domain"):
                    if not isinstance(meta.get(key), str) or not meta[key].strip():
                        issues.append(f"Métadonnée absente ou vide : {key}")
                versions = meta.get("shell-version")
                if not isinstance(versions, list) or not versions or not all(
                        isinstance(v, str) and v.strip() for v in versions):
                    issues.append("Liste de versions GNOME invalide")
                if f"schemas/{meta.get('settings-schema')}.gschema.xml" not in names:
                    issues.append("Schéma déclaré absent du ZIP")
                if not public:
                    continue
                uuid = meta.get("uuid", "")
                if (not isinstance(uuid, str) or not re.fullmatch(r"[\w.-]+@[\w.-]+", uuid, re.ASCII)
                        or uuid.lower().split("@")[-1] in {"example.org", "gnome.org"}):
                    issues.append("UUID de publication à définir")
                url = meta.get("url")
                support = urlsplit(url if isinstance(url, str) else "")
                if (support.scheme != "https" or not support.hostname or support.username is not None
                        or support.hostname in {"example.org", "localhost"}):
                    issues.append("URL de support HTTPS à renseigner")
        if public and not {"LICENSE", "COPYING"}.intersection(names):
            issues.append("Joindre la licence de distribution de l’extension")
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--public", action="store_true", help="Contrôler aussi les prérequis de publication")
    args = parser.parse_args()
    try:
        errors = audit(args.archive, public=args.public)
    except (BadZipFile, OSError, ValueError, AttributeError, TypeError) as exc:
        parser.error(str(exc))
    for problem in errors:
        print(problem)
    raise SystemExit(bool(errors))
