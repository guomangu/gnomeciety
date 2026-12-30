# Distribution privée

`make package` construit uniquement le RPM `distributed-desktops` pour l’architecture courante. Le manifeste `dist/SHA256SUMS` référence ce seul fichier. Les anciennes versions déjà présentes dans dist restent des archives. Le ZIP contrôlé reste dans build pour la préparation du store. DNF remplace les paquets compagnon antérieurs à 0.12.24. Le test d’archive vérifie cette règle et les dépendances obligatoires `remmina` et `remmina-plugins-rdp`, charge le schéma de l’extension depuis le compagnon et contrôle les composants du paquet, dont les modules de reprise des écrans, de rangement des fenêtres et de reprise des applications. `make check-rpm` signale aussi une copie utilisateur prioritaire ou en attente. Voir [installation et migration](../README.fr.md#installation-avec-dnf).

## Préparer le moteur du RPM privé x86_64

Le moteur privé est construit à partir des sources Lan Mouse 0.12.0 vérifiées et de `lan-mouse-portals.patch`. Le correctif découpe les barrières sur les bords exposés et contrôle les refus du portail. Vérifier les tests Rust de outer_edges.rs et les deux bancs d’entrées décrits dans [tests](../tests/README.md). Il demande la persistance InputCapture v2 dans le cache du profil et renouvelle les deux jetons avec des fichiers privés. Les sources originales, la licence, le correctif et le script de compilation accompagnent le binaire. La préparation requiert Rust, Cargo, patch et les dépendances du Cargo.lock amont. Seule cette préparation peut télécharger les dépendances. Le paquet se construit ensuite hors ligne.

```sh
mkdir -p build/lan-mouse
curl -fL https://codeload.github.com/feschber/lan-mouse/tar.gz/refs/tags/v0.12.0 -o build/lan-mouse/lm.tar.gz
python3 packaging/build_lan_mouse.py
sha256sum build/lan-mouse/lan-mouse-dd
make package
```

La livraison vérifie l’empreinte du moteur testé avant et après intégration. Pour une nouvelle compilation locale, vérifier les écarts de chaîne de compilation et refaire les essais de portails et de liaison avant d’actualiser BINARY dans lan_mouse.py. Ne pas remplacer le moteur par le binaire amont sans adaptation.

Le RPM exige Bubblewrap. L’exécutable privé se trouve sous /usr/libexec/distributed-desktops, ses sources sous /usr/share/doc/distributed-desktops et sa licence sous /usr/share/licenses/distributed-desktops. Pour les installations hors RPM, le compagnon recherche aussi le moteur dans le PATH et ~/.local/bin. Aucun moteur n’est ajouté au ZIP GNOME. Le paquet reste privé. Vérifier la distribution des sources et licences de toutes les dépendances avant toute diffusion publique.

[Contrôle du ZIP avec publication.py](../docs/PUBLICATION.md) avant diffusion. Le mode `--public` signale les décisions de publication en attente.


build.py prépare build/usr et le ZIP dans build. Le spec empaquette cet arbre via make package.
user.py installe séparément sous ~/.local avec contrôle des empreintes. make dry-run affiche les chemins.
smoke.py exerce le cycle utilisateur dans un HOME temporaire. build et dist sont régénérables et ignorés par Git.

Le binaire Rust impose un RPM de l’architecture locale à partir de 0.2.0. Le test utilisateur exerce check-host en simulation. session.py exécute le service construit et sa CLI en simulation sous dbus-run-session avec HOME et XDG temporaires. Lancer make check-session sur une machine autorisant les sockets Unix. Ce test indépendant de make check échoue explicitement si le courtier ne démarre pas.

distributed-desktops-pair est installé à côté du lanceur avec un lien dans bin. Le mode client crée un profil de lecture. Le mode host vérifie l’empreinte saisie localement avant ajout d’une entrée SSH limitée. pair_smoke.py teste deux répertoires personnels temporaires et une clé éphémère, sans serveur. Le RPM 0.4.0 couvre les deux rôles.

En 0.5.0, make check-session contrôle aussi l’aperçu et la bascule de retour confirmée dans le service simulé sur bus privé. Le test s’arrête si la route annoncée n’est pas simulée.

En 0.12.21, verify.py exige les contrôleurs isolatedPointer.js, isolatedBounds.js et isolatedScale.js ainsi que le lanceur game_isolation.py et le contrôle distant game_geometry.py et refuse l’ancien gameFullscreen.js. KWin est requis pour **Compatibilité accrue** et facultatif pour **Normal · Waypipe** sur le poste d’affichage. Vérifier la disponibilité du mode standard en son absence. Le ZIP embarque le XML du schéma, compilé à l’installation par GNOME. Les installations directes et RPM conservent le cache compilé. Le script extrait le RPM construit avec rpm2cpio et cpio puis teste la CLI contenue dans le paquet. make check-rpm compare la version du module dd, le RPM installé, la résolution du PATH et les commandes de bascule et d’identité. make install-rpm vérifie le manifeste local, le nom, la version et l’architecture avant DNF puis reprend le contrôle après la transaction. Par défaut, DNF résout les dépendances localement avec `--disablerepo=*`. Seule la valeur `DD_DNF_ONLINE=1` réactive les dépôts pour cette commande. Aucun fichier de dépôt n’est modifié. Conserver les avertissements et la confirmation de DNF. Le manifeste protège contre une erreur de fichier, sans authentifier l’éditeur. check_verify.py simule les écarts, une empreinte invalide et un retour de DNF sans changement de version. Les tests n’installent rien sur le système.

La version 0.6.0 vérifie aussi la présence des commandes pair, trust et
waypipe-check. Le scénario check-session contrôle un lancement simulé.
Les modules JS de l’assistant et des bureaux hybrides sont inclus dans
le ZIP et le RPM, les modules Python dans le RPM.

Les listes défilantes, les cartes Activités, la feuille de style et le guide de placement sont distribués dans les deux archives. Le RPM fournit aussi la commande de suggestion d’interface utilisée pour la création du profil.

La version 0.9.0 doit être installée des deux côtés pour tester le catalogue étendu et la nouvelle méthode du pont. Le ZIP seul ne met pas à jour les compagnons.

La 0.12.8 inclut les schémas de disposition, de consentement RDP et de jeu et leur lecteur côté compagnon. Pour valider le chemin installé, ouvrir le répertoire build/usr/libexec/distributed-desktops et exécuter `GSETTINGS_BACKEND=memory python3 -c 'from dd.game import preferences; print(preferences())'`. Le réglage initial est (60, True).

La vérification du RPM et de l’installation contrôle les modules de placement et la version du pont. Pour vérifier le code en mémoire après reconnexion, utiliser `distributed-desktops doctor --bridge`.

## Module KWin du RPM privé

Préparer gcc-c++, kwin-devel 6.8.4, kwayland-devel, qt6-qtbase-devel, qt6-qtdeclarative-devel, kf6-kconfig-devel, libepoxy-devel, libglvnd-devel, libxcb-devel et wayland-devel sur Fedora 45 x86_64. Lancer une fois `python3 packaging/build_pointer.py --fetch` pour obtenir et vérifier par SHA-256 l’en-tête privé KDE. Le répertoire généré build/kwin reste exclu de Git. DD_KWIN_SDK permet de choisir un préfixe de développement alternatif.

`make package` recompile ensuite hors ligne le [module privé](../native/README.md). Le RPM embarque les sources et dépend des bibliothèques de KWin, KWayland et Qt. Le ZIP GNOME ne contient pas le module. L’installation utilisateur sans RPM emploie le repli clavier. Valider avec le [banc KWin](../tests/kwin/README.md).

## Mutter 51.2 sur Fedora 45

Le correctif local [mutter-51.2-bounds.patch](mutter-51.2-bounds.patch) concerne la bibliothèque du compositeur sur le poste qui étend son bureau. Il vérifie l’appartenance du moniteur à la liste courante par identité avant le calcul des dimensions Wayland. Si la sortie a disparu, utiliser la cible valide de Mutter ou omettre les dimensions facultatives. Aucune assertion supprimée.

Base GPL-2.0-or-later, [SRPM Fedora 51.2-1.fc45](https://download.fedoraproject.org/pub/fedora/linux/updates/45/Everything/source/tree/Packages/m/mutter-51.2-1.fc45.src.rpm) vérifié par RPM le 30 décembre 2026, SHA-256 `3ae6e28c3a604ae8bde3a6574411bc655b926409e3bff72aafdb9d26e1b1de90`. Le SRPM local reprend la spécification avec Release 1.fc45.dd1 et Patch0 nommé monitor-bounds.patch appliqué par %autosetup. Reconstruction sur une machine Fedora 45 de développement disposant des dépendances du SRPM, avec deux tâches de compilation simultanées au plus

```sh
cd dist/mutter-51.2-dd1
sha256sum -c SHA256SUMS
nice -n 15 rpmbuild --rebuild --define '_smp_build_ncpus 2' --define '_lto_cflags %{nil}' --define 'debug_package %{nil}' mutter-51.2-1.fc45.dd1.src.rpm
```

Le dossier de distribution contient les deux RPM binaires x86_64 et noarch, les sources complètes et leur manifeste. Ces RPM locaux non signés restent séparés de `make package`. Pour la recette, privilégier [le chargement privé](../tests/rdp/README.md#comparaison-de-mutter) qui ne remplace rien. La validation ne couvre ni les pilotes physiques ni toute la suite de Mutter. Ne pas écraser une version plus récente.

Sur un poste de recette en 51.2-1.fc45 uniquement, prévoir une console de secours et conserver les RPM Fedora officiels correspondants. L’installation éventuelle se fait hors session graphique après sauvegarde du travail, en une transaction DNF avec les deux fichiers locaux. Contrôler la transaction avant validation. Pour revenir à Fedora, réinstaller ensemble les deux versions officielles par `dnf downgrade` depuis les fichiers conservés ou utiliser une mise à jour officielle plus récente. Vérifier après réouverture par `rpm -q mutter mutter-common`.
