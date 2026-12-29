"""Interactive Dell to Acer acceptance test, never installed by the RPM."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from dd import __version__, core, readiness, switch
from dd.cli import invoke
from . import roundtrip


def attempt(number, record):
    if not sys.stdin.isatty() or os.getenv("DD_SIMULATE") == "1":
        record("preflight", dict(state="REAL_TERMINAL_REQUIRED", ready=False))
        return False
    profile = core.hosts().get("acer")
    if not profile or profile.get("wan_enabled"):
        record("preflight", dict(state="LAN_PROFILE_REQUIRED", ready=False))
        return False
    peer = readiness.inspect("acer", connect=True)
    valid = (peer.get("control_ready", peer.get("ready")) is True and peer.get("simulation") is False
             and peer.get("mode") == "lan" and peer.get("peer") == "responded"
             and peer.get("peer_version") in (__version__, "0.12.17", "0.12.16", "0.12.15", "0.12.14", "0.12.13", "0.12.12", "0.12.11", "0.12.10", "0.12.9", "0.12.8", "0.12.5", "0.12.4", "0.12.3", "0.12.2", "0.12.1", "0.12.0", "0.11.1", "0.11.0", "0.10.0", "0.9.0", "0.8.0", "0.7.2", "0.7.1", "0.7.0", "0.6.1", "0.6.0", "0.5.4", "0.5.3", "0.5.2")
             and {"workspace.activate", "workspaces.list"} <= set(peer.get("effective", [])))
    preflight = dict(state="READY" if valid else "CHECK_HOST_FAILED", ready=valid)
    if valid:
        preflight["peer_version"] = peer["peer_version"]
    record("preflight", preflight)
    if not valid:
        print("Vérifier distributed-desktops check-host acer --connect")
        return False

    def local(method, signature, *args):
        if method in ("ListWorkspaces", "ActivateWorkspace") and core.hosts().get("acer") != profile:
            raise ValueError("ROUTE_MISMATCH")
        result = invoke(method, signature, *args)
        if method == "GetSnapshot" and roundtrip._route(result, "acer") != "lan":
            raise ValueError("ROUTE_MISMATCH")
        return result

    return roundtrip.run(local, "acer", number, switch.confirm, record)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, help="Position explicite, sinon choix d’un autre bureau")
    args = parser.parse_args(argv)
    if args.target is not None and args.target < 1:
        parser.error("Position à partir de 1")
    Path("build").mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", prefix="aller-retour-acer-", suffix=".json",
                                     dir="build", delete=False) as out:
        print("Rapport", out.name, flush=True)
        report = dict(schema=1, version=__version__, ready=False, stages={})

        def record(stage, data):
            report["stages"][stage] = data
            report["ready"] = stage == "return" and data["state"] == "VERIFIED"
            out.seek(0)
            json.dump(report, out, indent=2)
            out.truncate()
            out.flush()
            print(stage, data["state"], flush=True)
            if data["state"] == "ALREADY_ACTIVE":
                print("Ce bureau est déjà actif. Relancer sans --target pour en choisir un autre.")
            elif data["state"] == "NO_ALTERNATIVE":
                print("Un seul bureau est disponible. Ouvrir un deuxième bureau sur l’Acer.")
            elif data["state"] == "DENIED":
                print("Vérifier les droits et le réglage Autoriser le changement de bureau sur l’Acer.")

        try:
            if attempt(args.target, record):
                return 0
        except KeyboardInterrupt:
            record("stop", dict(state="INTERRUPTED", ready=False))
        except (ValueError, OSError):
            record("stop", dict(state="CHECK_FAILED", ready=False))
        print("Essai incomplet. Vérifier le bureau actif sur l’Acer avant toute nouvelle action.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
