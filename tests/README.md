# Validation hors ligne

`bash tests/overview-lab.sh --repair` vérifie les actions du menu avec une copie de V-Shell 125, deux moniteurs et quatre fenêtres GTK dans un Shell privé GNOME 51. Comparer avec `--native --isolate --only-primary` puis `--native --isolate` pour reproduire le changement bloqué et la permutation des fenêtres. `--vshell` vérifie le mode global. Sans V-Shell, utiliser `--native` ou `--only-primary`. Un succès en mode isolé confirme la reproduction du comportement attendu dans ce mode.

`test_codex_display.py` vérifie la stabilisation de la fenêtre et le nettoyage en GJS. `bash tests/grid-lab.sh --vshell` teste le clic sur les pages 2, 1 et 3 sur deux sorties privées. Ajouter --no-cards pour le témoin ou omettre --vshell pour le Shell standard. Le banc emploie des lanceurs inertes et une copie facultative de V-Shell. Sous charge, lancer un seul banc à la fois.

Pour le correctif Lan Mouse appliqué sur les sources 0.12.0, compiler depuis leur racine `rustc --edition 2021 --test input-capture/src/outer_edges.rs -o target/test-edge`, puis exécuter `target/test-edge`. Les tests de barrières ne simulent pas l’autorisation interactive de GNOME.

`test_retired_display.py` exécute les modules GJS de retrait d’écran dans un modèle local de Mutter. Il simule le retour automatique des fenêtres avant le signal final, le retrait simultané, les écrans vides, la renumérotation, les échecs et une migration tardive du gestionnaire de mosaïque. Il contrôle aussi la permutation atomique des tuiles, le délai déjà programmé et les positions par écran de Dash to Panel. Lancer `PYTHONPATH=tests python3 -m unittest test_retired_display`.

`PYTHONPATH=tests python3 -m unittest test_session_restore test_bus test_waypipe_restore` couvre les relances Waypipe après démarrage décalé, le verrouillage pendant une connexion, les profils isolés, les autorisations du Shell et les anciens pairs. Les échanges D-Bus passent par des tubes privés. SSH et les applications restent simulés.

`test_input_reboot.py` simule la disparition du récepteur avant le signal logind. `test_reboot_transport.py` distingue une rupture SSH avant envoi d’une demande d’écran sans réponse. `input-handoff.js` teste l’attente annulable et la suspension RDP via `test_display_link.py`.

`test_display_resume.py` vérifie arrivées décalées, changement de session, identité, profil Remmina et géométries partielles. Le [banc GNOME](rdp/README.md) exerce le passage de la capture aux reprises RDP.

Après `make build`, lancer `bash tests/waypipe_startup.sh` avec GNOME 51. Le ZIP et le gestionnaire démarrent sur un bus privé avec cinq profils persistés. Trois postes simulés répondent, deux reviennent pendant la suspension et les cinq applications sont comptées une seule fois après réactivation.

Après préparation du moteur dans build/usr, lancer `bash tests/input_layout_lab.sh` pour tester le placement GTK dans GNOME isolé. Le profil fictif ne donne accès à aucun bureau réel.

Après `make build`, exécuter `bash tests/input_startup.sh` avec GNOME 51 pour tester le démarrage du ZIP avec des réglages temporaires et un compagnon factice. Le laboratoire input_session_lab.py vérifie aussi le démarrage décalé, le refus d’un profil périmé et l’annulation pendant l’attente.

Avec le moteur privé 0.12.0 adapté et Bubblewrap, lancer `python3 tests/input_lab.py /chemin/lan-mouse` puis `python3 tests/input_session_lab.py /chemin/lan-mouse`. Le premier laisse le canal muet, le second simule le transport SSH et utilise des profils temporaires. Les deux utilisent les périphériques synthétiques du moteur sans bus de session.

`PYTHONPATH=tests python3 -m unittest test_remmina_view test_window_share test_menu test_bridge test_bus` vérifie les commandes Remmina sans connexion, les deux modes de partage, les refus du portail, le filtrage des sources, les tickets à usage unique et les contrôles du menu. Les réponses du portail y sont simulées. Refaire la [recette physique](../docs/ASSISTANT.md#fenêtre-déjà-ouverte-sur-le-poste-distant) avec une fenêtre de test sur une session source déverrouillée.

Avec GNOME Shell 51, SDL2 Wayland et libwayland-client sur Linux 64 bits, lancer `python3 tests/pointer-lab.py`. Ce banc utilise un bureau temporaire avec une sortie virtuelle, sans GPU ni connexion distante. Le client SDL imite le titre et le raccourci de KWin. L’identité et les réglages sont simulés. Le vrai contrôleur de l’extension reçoit deux clics et deux appuis sur Super depuis un siège virtuel. La trace Wayland privée doit confirmer deux verrouillages, trois mouvements relatifs pendant le premier dont deux après remplacement de la sous-surface, un mouvement après recapture et deux destructions volontaires du verrou sans événement `unlocked`. Ce test du repli clavier ne valide ni le module KWin natif ni Proton. Les traces sont supprimées à la fin du banc.

Pour un essai supplémentaire, lancer `bash tests/isolated-lab.sh` à la racine avec GNOME Shell 51, KWin, Waypipe, Xwayland-Satellite, SDL2 et Python avec PyGObject. Le script utilise un HOME temporaire, des bus privés et deux sorties virtuelles. Il ne nécessite ni serveur SSH ni jeu. Il démarre une extension de test qui simule l’identité du compositeur et les réglages. Le client SDL dessine dans X11 et doit recevoir deux clics et au moins six mouvements relatifs, avec passage de 1280 × 720 à 768 × 1024 puis retour. Le premier clic attend que SDL signale la disponibilité de sa surface dans le HOME temporaire. Les délais supposent une machine de test suffisamment rapide. Les avertissements des portails sans session graphique complète sont possibles. `LAB PASS` confirme la réception dans SDL. Ce test ne mesure ni les performances réseau ni les réactions de Proton.

`test_game_geometry.py` simule les tailles physiques des sorties, la hausse contrôlée du rendu de 1366 × 768 à 1920 × 1080 et le retour, un jeu de 12000 × 6750, un rendu enfant de 4800 × 2700 dans un parent de 1920 × 1080, les filiations ambiguës ou perdues, les changements de focus et les identités X11 et Steam. `test_game_isolation.py` et `test_steam_launch.py` vérifient le marqueur du ticket et la durée de vie du contrôleur sur le serveur Waypipe privé. Aucun écran réel ne change de taille.

`test_isolated_pointer.py` vérifie le routage des sous-surfaces après identification et la restauration au changement de focus, de plein écran et à la désactivation.

Depuis la racine du projet, lancer `python3 -B -m unittest discover -s tests -v`.
`test_offline.py` crée une configuration XDG et une base SQLite temporaires par test.
Il exerce le pair JSON en mémoire, les tickets et le simulateur. Les réponses SSH
et la route sont simulées. `test_bus.py` couvre le contrat du compagnon.
Aucun résultat de cette suite ne valide le matériel, la capture ou un serveur SSH réel.
`test_recovery.py` contrôle les délais, la suspension et le retrait de la minuterie sans attente réelle.

`test_doctor.py` isole le PATH dans un dossier temporaire et remplace les sondes
réseau, systemd et Rust par des scripts locaux. Il vérifie le contrat JSON,
la confidentialité du rapport et la distinction entre échec et résultat vide.
Les tests de liaison simulent sysfs et une route illisible indépendamment.

`test_plan.py` vérifie les arguments SSH et les refus du planificateur Rust par
ses flux standard, sans exécuter SSH. Lancer `make native` avant la suite Python.
Sans binaire dans `target/release`, ces tests sont ignorés.

test_readiness.py couvre le refus avant connexion et la négociation entre deux processus avec des commandes locales temporaires remplaçant ip, ssh-keygen et ssh. test_plan.py fait aussi interpréter les options par ssh -G sans connexion réseau.

`test_profiles.py` exerce les commandes `profiles` et `save-host` avec un HOME
et des répertoires XDG temporaires. Il contrôle les écritures concurrentes, les
refus sans modification, le champ Waypipe vide avec ou sans lancement et la séparation des droits entrants et sortants.

`prefs-smoke.js` charge les ressources GNOME Shell de la distribution,
le module empaqueté et son schéma. Avec `--import-only`, aucune fenêtre
n’est créée. La cible `make check-ui` demande une session graphique et
attend que la liste des hôtes temporaires soit disponible. Le backend
GSettings reste en mémoire. Le scénario ne lance aucun test SSH.
`test_recovery.py` vérifie aussi qu’une édition conserve les autres catalogues.

`test_bridge.py` vérifie la résolution du bus, les erreurs D-Bus et les
droits du pair. Deux scénarios exécutent le pont JavaScript dans GJS via
des flux Gio anonymes. Les espaces, les signaux et la session sont simulés.
Les contrôles de liste, d’activation et de refus ne nécessitent ni SSH
ni accès au bureau réel. Depuis la racine, lancer
`python3 -B -m unittest discover -s tests -p test_bridge.py`.

test_bridge_doctor.py vérifie les rapports locaux et distants, la conservation du format normal, la détection d’une installation incomplète et le filtrage des messages d’erreur.

`test_workspace_access.py` vérifie le consentement entrant et sortant avec les
mêmes identifiants dans une configuration temporaire. Il couvre la consultation
sans écriture, les refus, la révocation et les modifications concurrentes.
Aucune activation de bureau n’est envoyée.

`test_menu.py` exécute la logique du menu dans GJS. Les acteurs GNOME,
les hôtes et le bus sont simulés pour vérifier les droits, l’avertissement,
l’annulation, l’unicité de la commande et la relecture du bureau actif.
Le retour après réouverture est testé avec réordonnancement, changement
de session ou de bureau, retrait des droits et disparition du compagnon.
Une révision actualisée avant réouverture est utilisée pour le retour. Un
changement de révision pendant la confirmation bloque la commande.

test_switch.py couvre l’aperçu, l’annulation, la perte de session, le changement de révision et la vérification après activation. Le trajet aller-retour utilise le vrai Manager1 sur tubes Gio et deux hôtes simulés.

`test_version.py` compare la version du CLI, du diagnostic et du pair sur
les flux standard. Les sondes matérielles sont neutralisées. La simulation
vérifie aussi la compatibilité avec les anciens pairs sans version et le
filtrage des valeurs inattendues.

`test_prefs_version.py` exécute le code de détection GJS avec quatre
cas locaux dans un PATH temporaire. L’interface GTK et le réseau ne
sont pas nécessaires pour ce test.

`test_roundtrip.py` simule les réponses du compagnon pendant deux confirmations
distinctes. Le retour suit le bureau d’origine après réordonnancement. La suite
vérifie les refus sur changement de session, de bureau actif ou de route, la
suppression du bureau initial et l’absence de nouvelle tentative après une
réponse incertaine. Aucune commande distante n’est envoyée.

`test_recette_cli.py` vérifie les versions compatibles du pair, le prévol LAN, le terminal interactif,
le refus de la simulation et le rapport privé après interruption.

`test_identity.py` remplace le nom de machine, le compte, les interfaces et
l’empreinte publique SSH par des données fictives. Il contrôle le filtrage
IPv4 privé et distingue une liste vide d’une sonde indisponible.

`test_profile_form.py` exécute la validation et le bouton Enregistrer sous
GJS avec des widgets et une commande simulés. Il vérifie les messages par
champ, les chemins de clés et la modification sans Waypipe. Aucun écran,
fichier de clé ou profil réel n’est utilisé.

`test_pair_keys.py` utilise OpenSSH en local et des clés jetables dans un
HOME et des répertoires XDG temporaires. Il vérifie les empreintes, les
conflits, les liens symboliques et la révocation sélective sans connexion.
Exécuter sous un compte non privilégié, car l’appairage refuse root.

`test_pair_upgrade.py` commence avec le script historique, ajoute une
identité Waypipe et la retire dans deux dossiers personnels temporaires.
Le contrôle des empreintes et du consentement est aussi exécuté sous GJS
sans session Shell. `test_pair_keys.py` vérifie notamment la concordance
de clés OpenSSH chiffrées et de leurs fichiers publics.

`test_inbox.py` isole les invitations, leur remplacement et leur expiration.
`test_trust.py` protège les entrées connues. `test_pair_upgrade.py` exerce
le dépôt et la réception dans des processus distincts. `test_waypipe.py`
intercepte les transports et le lancement du processus distant. Les tests
de menu et de bus couvrent la recherche, les confirmations, les déplacements
et les changements de droits. La simulation ne démontre pas un rendu Wayland.

`test_reconnect.py` isole le diagnostic du canal de contrôle des prérequis
Waypipe. Les identités, la route et le processus SSH sont simulés. Les tests
vérifient les erreurs renvoyées sans divulgation ni nouvel essai automatique.

`test_menu.py` exécute les callbacks différés via GLib et vérifie le double
clic, la destruction d’un bouton, la reprise après démarrage, les cartes en
lecture seule et le rejet des réponses tardives. Les délais et routes LAN
sont testés sans connexion ni modification des préférences réelles.

`test_waypipe.py` vérifie aussi les refus avant lancement. Sans autorisation
distante, la négociation s’arrête après `hello`. Les clés manquantes,
l’authentification refusée et un ancien compagnon sont simulés sans réseau.

`test_activities.py` simule les acteurs de la vue et décode de vrais variants Mutter synthétiques. `test_bus.py` vérifie aussi le refus de lancement depuis la recherche. La géométrie visuelle et la connexion RDP restent à contrôler en session.

`test_menu.py` simule le défilement de 100 entrées et le focus par page. `test_profile_form.py` et `test_identity.py` couvrent le remplissage LAN et le refus des routes incertaines. Voir [la recette UX](../docs/AUDIT_UX.md) pour le matériel.

`test_scroll_signals_installed_shell` vérifie les signaux du défilement contre St 51 installé sans lancer le Shell. Test ignoré si le typelib est absent.

`test_placement.py` couvre le menu Écrans avec et sans écran virtuel, les quatre géométries, les refus de Mutter et le changement de moniteur pendant une action. Les appels de configuration sont simulés et les variants GJS sont réels.

`test_display_link.py` vérifie consentement et profil RDP sans connexion. `test_bridge.py` traverse le pont GJS et teste le verrouillage. `test_catalog_launch.py` utilise des entrées desktop synthétiques et `test_waypipe.py` contrôle la négociation Xwayland.

`test_link_stats.py` couvre le changement de lien, l’horloge et les compteurs. `test_game.py` vérifie le ciblage des lanceurs, la négociation vidéo, les options GJS et l’accord par pair. `test_pair_keys.py` vérifie la lecture de la source autorisée sans modifier les clés.

Depuis la racine, utiliser `python3 -m unittest discover -s tests -p test_scroll.py` et remplacer le motif par test_layout_memory.py ou test_rdp_sync.py. Les scénarios utilisent des acteurs, écrans et secrets fictifs. La vérification matérielle reste décrite dans [l’audit](../docs/AUDIT_UX.md).

`test_scroll.py` simule le survol des lignes partiellement visibles. `test_fullscreen.py` couvre le lancement local et les fenêtres Remmina simulées, y compris les cas ambigus et le délai maximal.

`test_window_fit.py` vérifie la géométrie. `test_imported_windows.py` simule les signaux Mutter, la suspension des ajustements et leur reprise. `test_menu.py` vérifie les transitions GNOME, la mention O-Tiling et la déconnexion du signal. `test_waypipe_sessions.py` utilise des processus locaux de test isolés. Exécuter depuis la racine avec `make check`.

`test_corner.py` simule la traversée entre moniteurs et le survol. Les tests du pont et `test_prefs_version.py` contrôlent les versions chargées. `test_steam_launch.py` vérifie les commandes locales, le ticket unique et les erreurs sans ouvrir de jeu.

Vérifier la confirmation et son annulation dans test_menu, le ticket et le délai de fermeture dans test_steam_launch, les démarrages concurrents dans test_waypipe_sessions et les actions manuelles du moniteur virtuel dans test_placement. Les tests utilisent des doubles pour Steam et Mutter.

Le test de récupération dans test_menu distingue Steam du jeu réduit par les indications du compagnon et vérifie l’absence de second lancement. test_waypipe sépare les deux processus. test_placement couvre le centrage et la restauration sur moniteur virtuel.

Les tests `test_steam_probe.py` et `test_steam_events.py` distinguent auxiliaire, lanceur, jeu et résultat inconnu avec des processus fictifs. Les journaux synthétiques couvrent les événements antérieurs au lancement, les identifiants voisins et les limites de lecture. `test_waypipe.py` simule la fin tardive du transport et vérifie que seul le code filtré est journalisé, sans nouvel essai.

Les tests GJS `test_recovery_geometry.py` et `test_window_recovery.py` vérifient le confinement à une zone de travail logique physique ou virtuelle, les dépôts après déplacement ou redimensionnement, le retrait d’un moniteur, les marges d’ombre GTK et les tampons aberrants, le respect des minima et des fenêtres gérées par Mutter, sans correction pendant le glissement ni boucle de redimensionnement. Vérifier aussi les boutons natifs dans une session GNOME.

Les suites `test_window_recovery.py` et `test_imported_windows.py` couvrent aussi l’exclusion du jeu DX9. `test_steam_events.py` distingue une décision Cloud en attente d’une action déjà poursuivie.

`test_panel_trial.py` simule les changements temporaires de Mutter, l’expiration, une réponse tardive, la désactivation, les changements de topologie et la suspension de la mémorisation. Rejouer avec `python3 -B -m unittest discover -s tests -p test_panel_trial.py`.

`test_menu.py` vérifie les actions fenêtrée et plein écran isolé, le retrait du plein écran direct, la disparition de `game.modes` ou de `game.isolated`, les avertissements et la reprise du focus sur une fenêtre réduite sans lancement. `test_steam_launch.py` couvre les cibles `game-720p` et `game-1080p`, le refus des pairs anciens et la protection d’une partie détectée avant émission du ticket et avant fermeture de Steam.

Les tests de placement simulent aussi le maintien jusqu’à la fermeture DX9. `test_game_pointer.py` couvre les quatre barrières et leur retrait, `test_window_tools.py` la conservation des réglages locaux, `test_game_display.py` la sauvegarde et le périmètre de la synchronisation Proton. Compléter avec le contrôle matériel de docs/ASSISTANT.md.

`make check-ui` charge les préférences compilées dans une session graphique. Le test attend la promesse de chargement sans boucle principale imbriquée pour laisser GJS traiter les réponses du compagnon.

`test_bus.py` vérifie la capacité locale et la conversion de `game-isolated` en `game-1080p` sans MangoHud pour le pair. `test_game_isolation.py` couvre le lancement Waypipe sur une seule sortie KWin imbriquée, la demande H.264 dans les deux modes pour jeux et applications, y compris avec un ancien pair, le refus explicite sans repli vidéo et l’attestation du processus de jeu, les journaux de mode sans ticket et les erreurs sans repli implicite. Les tests hors ligne ne démarrent pas le jeu. Sur le Dell, vérifier les quatre coins et les clics du menu après déplacement et retour du focus, puis quitter Steam et contrôler la fermeture de la session imbriquée.

Pour la souris, `test_menu.py` et `test_game.py` distinguent la capture au clic en mode isolé, la libération par Windows (Super) et le raccourci du mode direct. Ils contrôlent aussi le catalogue anglais compilé. `test_isolated_pointer.py` exécute le contrôleur GJS sur un siège simulé sans accès au clavier réel. Il vérifie le relâchement du clic de focus dans la fenêtre, le diagnostic après deux échecs, les tentatives bornées d’identification sans rejouer un clic, le refus de capture hors de la fenêtre, les confirmations tardives et la libération. `test_bus.py`, `test_waypipe_sessions.py` et `test_game_isolation.py` vérifient les périmètres distincts des jeux et des applications avec capture explicite, le refus des miroirs et le contrôle de l’appelant GNOME Shell pour `SetIsolatedPointer`. Le transport natif est simulé dans le test D-Bus. Après une erreur ambiguë, aucune touche de secours ne doit être envoyée. Lancer `PYTHONPATH=tests python3 -B -m unittest test_isolated_pointer test_menu test_bus test_waypipe_sessions test_game_isolation`. Rejouer la suite sur le Dell pour confirmer la caméra en partie et le retour du pointeur au bureau.

`test_isolated_bounds.py` vérifie sous GJS l’intersection locale entre tampon et moniteur, y compris pour un cadre surdimensionné ou sans recouvrement. Il couvre les cycles de plein écran, les transferts entre échelles, le glissement libre, les réponses tardives, la fermeture et la préservation des découpes tierces.

`test_isolated_scale.py` contrôle le placement initial des jeux sur la sortie principale, le refus d’identité et l’annulation au déplacement ou à la fermeture. Il simule les transferts entre sorties à 100 % et 250 %, les transferts entre définitions différentes à échelle identique et les changements de mode sur place. Il vérifie la fin du glissement, le report pendant l’aperçu, l’annulation à la fermeture et l’absence de boucle ou de réaction au survol. `test_menu.py` réserve le contrôle `IsIsolatedClient` au recalcul et réserve `IsIsolatedGameClient` au retour manuel du jeu et au repli sur les anciens compagnons. Lancer `PYTHONPATH=tests python3 -B -m unittest test_isolated_scale test_isolated_pointer test_menu` avant la recette sur matériel.

L’action de retour sur l’écran principal est testée dans `test_menu.py` avec des réponses D-Bus simulées dans le désordre. Seul un jeu authentifié peut être déplacé. Les cas de refus couvrent la fermeture, le changement de PID, le verrouillage de session, la demande remplacée et plusieurs jeux. Une fenêtre déjà sur le principal retrouve le plein écran sans déplacement. Une intervention manuelle avant la sortie du plein écran annule la correction. Les deux suites simulent le retour involontaire sur l’ancien moniteur au retrait du plein écran. Elles vérifient la destination finale et l’absence de nouvelle boucle.

Dans le catalogue, `test_menu.py` vérifie les deux actions « Normal · Waypipe » et « Compatibilité accrue · plein écran isolé sans MangoHud », y compris pour Steam et les jeux. Il teste le retrait des droits, le changement de route, la désactivation du second choix avec un compagnon ancien et la sélection du profil de jeu annoncé. Les noms des machines et du jeu de recette sont interdits dans le code et les traductions de l’extension.

`test_bus.py` vérifie les capacités locales `app.safe` et `app.isolated` ainsi que la requête sans paramètres de jeu. `test_game_isolation.py` contrôle l’environnement du compositeur, exécute le préfixe de nettoyage distant hors réseau et vérifie la préservation des autres bibliothèques et couches graphiques. Il couvre le transport Wayland natif et Xwayland, la confidentialité des arguments, le plein écran sans géométrie imposée aux applications ordinaires et la séparation de la capture de souris. Lancer ces suites avec `PYTHONPATH=tests python3 -B -m unittest test_menu test_game test_bus test_game_isolation`.

`test_menu.py` vérifie le chargement automatique des bureaux LAN, le menu unique par poste et les droits distincts après plusieurs actualisations. `test_display_link.py` contrôle le placement de la commande d’extension d’écran et les demandes entrantes.

Le laboratoire `python3 tests/input_session_lab.py build/usr/libexec/distributed-desktops/lan-mouse` lance deux moteurs isolés à saisie simulée. Le transport SSH et le réveil du processus sont simulés. Il vérifie le refus du catalogue seul et le démarrage depuis le seul émetteur après appairage complet. Le pont RequestInput et le menu sont testés séparément par test_bridge et test_menu.

`bash tests/input_startup.sh` ouvre deux fois la grille et une fois Activités dans GNOME isolé, avec un compagnon factice. Il vérifie la conservation du même processus puis son arrêt à la désactivation. `python3 tests/input_portal_lab.py build/usr/libexec/distributed-desktops/lan-mouse` lance le moteur livré dans Bubblewrap avec un bus privé et des portails factices. Aucun périphérique réel. Vérifier la première demande, le renouvellement des jetons et le refus sans nouvelle demande.

`bash tests/input_startup.sh recent` simule une direction connue sans profil GSettings. La commande doit être réactive. Le clic enregistre le bord sans établir de liaison. Après désactivation et réactivation, le compagnon factice doit recevoir une seule commande de reprise vers la gauche. Le laboratoire GTK vérifie la case de démarrage décochée par défaut.

Le scénario de démarrage décalé dans `tests/input_session_lab.py` conserve le processus émetteur initial pendant les étapes RETRY, WAIT_GNOME et WAIT_UNLOCK. Après PORTAL, ARMED et ENTERED, simuler la veille puis vérifier RECONNECT, WAIT_UNLOCK et un nouveau passage du pointeur avec le même émetteur. Un autre scénario simule une sortie SSH 255 puis un arrêt volontaire du récepteur. `test_input_share.py` couvre cent réponses de session verrouillée, l’annulation, le changement de clé et les refus définitifs. `test_menu.py` vérifie la suspension locale sans relance après ouverture du portail.

Le [banc du module natif](kwin/README.md) vérifie les changements de verrou et la réception X11 via Waypipe. test_native_pointer.py contrôle la portée du plugin et les erreurs du transport. Lancer `PYTHONPATH=tests python3 -B -m unittest test_display_link test_menu test_input_share` pour le verrou local `dd-input.lock` et les transitions de partage. `input-handoff.js` utilise les contrôleurs réels avec horloge et processus simulés. Il vérifie la fermeture par EOF, l’attente de fin du processus, les refus de réception, la stabilisation, le délai d’autorisation et la reprise du profil choisi. Le banc `input_startup.sh` traite sa sortie unique Meta-0 comme un écran physique dans la seule copie temporaire de l’extension. Aucune connexion RDP réelle.

Les variantes `--windows` et `--tiler` vérifient le rangement de fenêtres GTK sur bureaux fixes et dynamiques. Le [banc RDP et EIS](rdp/README.md) complète les simulations JS par trois créations et retraits de moniteur PipeWire avec le vrai Shell et de vrais périphériques libei.
