# Recette du 28 décembre 2026

**Prototype expérimental.** Aucune validation physique à deux postes. Aucun réglage réel modifié. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Le poste Acer n’a pas été inventorié.

## Preuves reproductibles

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 38 tests Python et 9 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- `dbus-run-session -- true` échoue au bind dans le bac à sable. Les tests Gio utilisent deux tubes anonymes et le vrai protocole D-Bus, sans courtier de session ni Shell actif. Pas de connexion SSH réelle. Les résultats antérieurs de l’utilisateur restent distincts.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.4.0*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Installation RPM système et activation Shell non réalisées.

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

## Session du Dell et version 0.4.0

Les fichiers locaux build/diagnostic-dell.json et build/test-session.log de la version précédente ont été lus puis préservés, empreintes inchangées. Dans le terminal GNOME du Dell, bus, Wayland, netlink et rendu Intel accessibles, GNOME Remote Desktop actif, Ethernet à 1 000 Mbit/s, route directe sur l’interface attendue. Le compagnon était inactif au moment du relevé. Moonlight est installé en Flatpak. Le courtier privé, la CLI et le catalogue ont répondu, avec activation sur hôtes simulés. La présence de l’Acer au bout du câble reste à vérifier.

Pour la 0.4.0, make package valide aussi rustfmt et Clippy. OpenSSH 10.6p1 interprète les options via ssh -G sans connexion. Deux processus locaux testent la négociation puis le retrait des droits avec un substitut de transport. Le binaire extrait du RPM réussit check-host en simulation. Le contrôle local de la cible réelle renvoie HOST_NOT_CONFIGURED. Préparer les deux profils et vérifier les empreintes avant tout essai réel. Le nouveau paquet n’a pas été testé sur le bus GNOME du Dell.

Rust et Cargo 1.100.1 compilent la politique SSH et le diagnostic sans registre. Les sources locales incluent zbus 6.6.0, Tokio 1.54.2, serde 1.0.230 et tracing 0.1.44. Une résolution Cargo isolée hors ligne échoue sur tracing-attributes puis async-trait pour zbus seul. Le registre distant reste inaccessible ici. Le service Gio fonctionne indépendamment de ce portage.

## Configuration et interface 0.4.0

make package charge le module de préférences empaqueté avec GJS, les ressources GNOME Shell, le schéma et les API libadwaita. Les formulaires et droits locaux utilisent les commandes profiles et save-host validées hors ligne. Le test graphique make check-ui a atteint Gtk.init_check puis échoué faute d’accès à l’écran dans Codex. Rejouer cette cible depuis le terminal GNOME. Aucune revue visuelle revendiquée.

Le scénario packaging/pair_smoke.py passe sur l’arbre de construction et sur le contenu du RPM extrait. Deux dossiers temporaires et une paire Ed25519 jetable couvrent le refus d’empreinte erronée, la répétition sans doublons, le conflit de profil, la préservation des droits existants et la présence des restrictions SSH. Aucun serveur SSH contacté. Les quatre branches sont intégrées et les README des dossiers concernés et leurs index ont été revus. Pour la recette réelle, suivre [les commandes par poste](docs/CONNEXION.md).
