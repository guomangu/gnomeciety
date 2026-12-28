# Recette du 28 décembre 2026

**Prototype expérimental.** Connexion réelle, catalogue et lecture des bureaux confirmés en 0.4.0 par les essais utilisateur. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Acer sous GNOME Shell 51.2 avec RPM 0.4.0 vérifié.

## Preuves reproductibles

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 78 tests Python, 5 tests de distribution et 9 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- `dbus-run-session -- true` échoue au bind dans le bac à sable. Les tests Gio utilisent deux tubes anonymes et le vrai protocole D-Bus, sans courtier de session ni Shell actif. Aucune connexion SSH depuis Codex.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.5.1*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Mise à niveau des postes et bascule réelle à valider.

| Recette | Niveau et suite |
|---|---|
| T01 | Non exécuté. Vérifier 20 cycles en session GNOME jetable. |
| T02 | Recherche et reprise simulées. Vérifier l’hôte éteint et le temps de réponse. |
| T03 | Adaptateurs fixes. Vérifier les libellés hostiles dans le Shell. |
| T04 | Réservation interrompue et consommateur unique simulés. |
| T05–T07 | Non exécutés. Tester collision X11, GPU, trois écrans et échelle avec accord. |
| T08 | Révision périmée refusée en simulation. Tester déplacement réel. |
| T09 | Aller-retour en simulation. Essai physique à réaliser. Client externe à contrôler manuellement. |
| T10–T11 | Refus de source ambiguë simulé. Surveillance et suspension des flux externes indisponibles. |
| T12 | Clé modifiée, expiration et révocation simulées. |
| T13–T15 | Route incorrecte refusée et hôtes séparés en simulation. Tester coupure physique, noms identiques et VPN. |
| T16 | Non exécuté. Tester LAN puis WAN distinct, jeu, son, manette et pertes. |
| T17 | Installation, seconde installation et retrait en HOME temporaire, profil Remmina témoin préservé. |
| T18 | Non exécuté. Refaire l’inventaire au retour de veille. |

Mesurer sur les postes 30 actions et 30 minutes par mode selon §13 du cahier. Les objectifs de latence, de charge et d’images par seconde ne sont pas mesurés. Les favoris, la gestion avancée des fenêtres et sources, la supervision des processus détachés et le portage Rust restent ouverts.

Références consultées le 28 décembre 2026, pages vivantes sans révision figée : [GNOME SearchProvider2](https://developer.gnome.org/documentation/tutorials/search-provider.html), [OpenSSH](https://man.openbsd.org/ssh), [sshd](https://man.openbsd.org/sshd), [Sunshine](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) et [Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide).

## Contrôle physique et pont GNOME

Les résultats locaux build/connexion-reelle.json et build/applications-acer.json attestent une réponse LAN réelle, les droits catalog.list et workspaces.list et la découverte de la calculatrice. Le statut unknown initial précède les lectures du service. Une négociation réussie ne prouve pas la disponibilité de chaque fonction.

Après réouverture de la session graphique Acer, build/test-bureaux-acer.log contient une liste réelle de révision 1. Le bureau 1 est actif avec deux fenêtres, le bureau 2 inactif et vide. L’objet du pont répond. Ne pas conserver ni réutiliser les identifiants de ce relevé. La lecture locale du profil Dell indique read vrai et activate faux. Aucun droit réel modifié.

## Bascule et installation 0.5.1

Le fichier build/apercu-acer.json confirme la prévisualisation du bureau 2 depuis le bureau 1 avec local_permission false. build/bascule-acer.json est vide. La CLI a rejeté les deux commandes avant exécution. Le RPM Dell et /usr/bin/distributed-desktops correspondent à 0.4.0 alors que le dépôt et le RPM extrait 0.5.0 comportent les commandes. Le journal DNF accessible confirme 0.4.0 sans expliquer l’absence de mise à niveau. Version Acer à contrôler indépendamment. Aucun droit ni service réel modifié.

make check-rpm signale l’écart sur le Dell. make package teste désormais l’exécutable du RPM extrait, la version et les commandes workspace-access et switch. Le programme de mise à jour est testé avec une transaction simulée, jamais avec sudo réel. Les empreintes du RPM et du ZIP sont vérifiées. Revue des README des modules, des tests et des guides effectuée. Pour la reprise, voir [le guide](docs/BASCULE.md). En 0.5.1 comme en 0.5.0, la bascule avec confirmation a été testée par Gio sur hôtes simulés. Le rendu réel du menu et le changement de bureau sur Acer restent à valider.

Le service utilise Python/Gio avec une politique SSH native Rust. Registre local incomplet pour zbus et tracing.
