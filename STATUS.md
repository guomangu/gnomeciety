# Recette du 28 décembre 2026

**Prototype expérimental.** Connexion réelle et catalogue confirmés en 0.4.0 par les essais utilisateur. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Acer sous GNOME Shell 51.2 avec RPM 0.4.0 vérifié.

## Preuves reproductibles

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 52 tests Python et 9 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- `dbus-run-session -- true` échoue au bind dans le bac à sable. Les tests Gio utilisent deux tubes anonymes et le vrai protocole D-Bus, sans courtier de session ni Shell actif. Aucune connexion SSH depuis Codex.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.4.1*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Mise à niveau 0.4.1 et activation sur Acer à valider.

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

## Contrôle physique et pont GNOME

Les résultats locaux build/connexion-reelle.json et build/applications-acer.json attestent une réponse LAN réelle, les droits catalog.list et workspaces.list et la découverte de la calculatrice. Le statut unknown initial précède les lectures du service. Une négociation réussie ne prouve pas la disponibilité de chaque fonction.

Sur l’Acer, la vérification RPM est silencieuse, les fichiers présents, la session locale active et les extensions autorisées. GNOME ne répertorie pas l’extension. Bridge1.List répond UnknownMethod pour l’objet absent. L’erreur distante BACKEND_MISSING a été écrite sur stderr, le fichier bureaux-acer.json est vide. Vérifier la découverte après réouverture de la session graphique, sans refaire l’appairage. Voir docs/CONNEXION.md.

En 0.4.1 le pont JavaScript et le client Gio échangent sur des tubes anonymes avec Meta et la session simulés. Vérifications de droits, verrouillage, révision, délais, absence de bus et d’objet distinctes. Le rendu GTK, la lecture réelle des bureaux et leur activation restent à vérifier. Les réglages et preuves utilisateur sont préservés. Les README des dossiers concernés et leurs index ont été revus.

Le service reste en Python/Gio avec politique SSH native Rust. Registre local insuffisant pour zbus et tracing, notamment async-trait et tracing-attributes.
