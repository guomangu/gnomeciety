# Recette du 28 décembre 2026

**Prototype expérimental.** Aucune validation physique à deux postes. Aucun réglage réel modifié. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Le poste Acer n’a pas été inventorié.

## Preuves reproductibles

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 19 tests Python et 4 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- `dbus-run-session -- true` échoue au bind dans le bac à sable. Les tests Gio utilisent deux tubes anonymes et le vrai protocole D-Bus, sans courtier de session ni Shell actif. Pas de connexion SSH réelle. Les résultats antérieurs de l’utilisateur restent distincts.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.2.0*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Installation RPM système et activation Shell non réalisées.

| Recette | Niveau et suite |
|---|---|
| T01 | Non exécuté. Vérifier 20 cycles en session GNOME jetable. |
| T02 | Recherche et reprise simulées. Vérifier l’hôte éteint et le temps de réponse. |
| T03 | Adaptateurs fixes. Vérifier les libellés hostiles dans le Shell. |
| T04 | Réservation interrompue et consommateur unique simulés. |
| T05–T07 | Non exécutés. Tester collision X11, GPU, trois écrans et échelle avec accord. |
| T08 | Révision périmée refusée en simulation. Tester déplacement réel. |
| T09 | Non exécuté. Client externe à contrôler manuellement. |
| T10–T11 | Refus de source ambiguë simulé. Surveillance et suspension des flux externes indisponibles. |
| T12 | Clé modifiée, expiration et révocation simulées. |
| T13–T15 | Route incorrecte refusée et hôtes séparés en simulation. Tester coupure physique, noms identiques et VPN. |
| T16 | Non exécuté. Tester LAN puis WAN distinct, jeu, son, manette et pertes. |
| T17 | Installation, seconde installation et retrait en HOME temporaire, profil Remmina témoin préservé. |
| T18 | Non exécuté. Refaire l’inventaire au retour de veille. |

Mesurer sur les postes 30 actions et 30 minutes par mode selon §13 du cahier. Les objectifs de latence, de charge et d’images par seconde ne sont pas mesurés. Les favoris, la gestion avancée des fenêtres et sources, l’appairage assisté, la supervision des processus détachés et le portage Rust restent ouverts.

Références consultées le 28 décembre 2026, pages vivantes sans révision figée : [GNOME SearchProvider2](https://developer.gnome.org/documentation/tutorials/search-provider.html), [OpenSSH](https://man.openbsd.org/ssh), [sshd](https://man.openbsd.org/sshd), [Sunshine](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) et [Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide).

## Prévol 0.2.0

Rust et Cargo 1.100.1, GCC 16.2.1, xdpyinfo 1.4.0 et libva-utils 2.24.0 présents. Le diagnostic observe une liaison physique à 1 000 Mbit/s. Depuis Codex, D-Bus, Wayland et netlink sont bloqués, /dev/dri est invisible. Les services sont donc indéterminés. make check-session échoue au démarrage du courtier privé (bind interdit). Refaire les [contrôles locaux](README.fr.md) dans le terminal GNOME. Le profil client reste à préparer. Les outils rustfmt et clippy sont facultatifs pour ce lot. Le registre crates.io est inaccessible depuis la session.
