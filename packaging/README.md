# Distribution privée

La version 0.12.23 suggère Bubblewrap. Lan Mouse reste un binaire externe facultatif. Vérifier les deux modules Python du [partage sans vidéo](../docs/PARTAGE_ENTREES.md) dans le paquet.

Pour la 0.12.22, le RPM suggère Remmina et les modules du portail et de la visionneuse. Ces dépendances facultatives sont à contrôler avant un partage. Le contrôle du RPM complet vérifie la présence de window_share.py.

`make package` lit l’UUID dans les métadonnées, contrôle le ZIP puis construit deux RPM privés incompatibles entre eux. Choisir le RPM complet pour la recette habituelle ou la variante `distributed-desktops-companion` avec une extension installée séparément. La variante embarque son propre schéma dans libexec. Le contrôle extrait les deux RPM, vérifie leurs commandes et charge le schéma du compagnon sans accès au bureau. Le manifeste couvre les trois fichiers. `make install-rpm` reste réservé à la variante complète.
[Contrôle du ZIP avec publication.py](../docs/PUBLICATION.md) avant diffusion. Le mode `--public` signale les décisions de publication en attente.


build.py prépare build/usr et le ZIP dans build avant copie vers dist par make package. Le spec empaquette cet arbre via make package.
user.py installe séparément sous ~/.local avec contrôle des empreintes. make dry-run affiche les chemins.
smoke.py exerce le cycle utilisateur dans un HOME temporaire. build et dist sont régénérables et ignorés par Git.

Le binaire Rust impose un RPM de l’architecture locale à partir de 0.2.0. Le manifeste SHA256SUMS cible le RPM courant et le ZIP. Le test utilisateur exerce check-host en simulation. session.py exécute le service construit et sa CLI en simulation sous dbus-run-session avec HOME et XDG temporaires. Lancer make check-session sur une machine autorisant les sockets Unix. Ce test indépendant de make check échoue explicitement si le courtier ne démarre pas.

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
