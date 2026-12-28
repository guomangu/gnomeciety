# Recette du 28 décembre 2026

**Prototype expérimental.** Connexion réelle, catalogue et lecture des bureaux confirmés en 0.4.0 par les essais utilisateur. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Acer sous GNOME Shell 51.2 avec compagnon 0.5.1 détecté.

## Preuves reproductibles

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 108 tests Python, 5 tests de distribution et 9 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- `dbus-run-session -- true` échoue au bind dans le bac à sable. Les tests Gio utilisent deux tubes anonymes et le vrai protocole D-Bus, sans courtier de session ni Shell actif. Aucune connexion SSH depuis Codex.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.5.4*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Aller-retour réel confirmé en CLI.

| Recette | Niveau et suite |
|---|---|
| T01 | Non exécuté. Vérifier 20 cycles en session GNOME jetable. |
| T02 | Recherche et reprise simulées. Vérifier l’hôte éteint et le temps de réponse. |
| T03 | Adaptateurs fixes. Vérifier les libellés hostiles dans le Shell. |
| T04 | Réservation interrompue et consommateur unique simulés. |
| T05–T07 | Non exécutés. Tester collision X11, GPU, trois écrans et échelle avec accord. |
| T08 | Révision périmée refusée en simulation. Tester déplacement réel. |
| T09 | Deux changements réels en CLI. Tester trois cartes dans le menu, un seul client actif et le retour Dell accessible. |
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

## Bascule sur le LAN Dell–Acer

Le rapport local `build/aller-retour-acer-i3xc9gw7.json` confirme trois
bureaux sur l’Acer. Le Dell 0.5.3 a demandé puis observé les passages
1 → 2 et 2 → 1. Les deux étapes valent VERIFIED. La sortie associée de
`check-host acer --connect` indique un pair 0.5.2, sans simulation, avec
les trois droits effectifs. Le contrôle du RPM Dell 0.5.3 a réussi.
Ce résultat valide le [parcours CLI](recette/README.md).

## Menu GNOME 0.5.4

La vérification graphique de [Revenir au bureau précédent](docs/BASCULE.md)
reste à effectuer sur le Dell. Les tests GJS utilisent des menus simulés.
Le formulaire et la copie des informations d’identité restent à vérifier
à l’écran. Le bac à sable ne fournit pas la session GNOME et interdit la
création du socket du bus privé. Les README et guides concernés ont été revus.
