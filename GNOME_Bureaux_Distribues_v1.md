# Bureaux distribués pour GNOME 51
## Cahier des charges et ordre de mission pour l’agent de développement

Version 1.0 · 28 décembre 2026 · Plateforme de référence Ultramarine 45, GNOME Shell 51.2 sous Wayland

## 1. Mission et définition du résultat

Livrer une extension installable sur les deux postes et un compagnon utilisateur. Depuis le Dell, l’utilisateur doit pouvoir ouvrir une application exécutée sur l’Acer, retrouver une session Acer déjà ouverte et jouer sur l’écran externe. Le fonctionnement local doit rester disponible sans Internet. Proposer le même accès à travers un réseau privé distant, sur activation explicite.

Proposer exactement deux lancements pour chaque application Waypipe autorisée. Normal affiche ses fenêtres directement. Compatibilité accrue utilise un bureau isolé plein écran sur une seule sortie, sans MangoHud. Demander H.264 dans les deux modes et distinguer la demande de la compression réellement obtenue. Découvrir les hôtes, applications et écrans à l’exécution. Les postes et logiciels cités dans la recette ne doivent pas être nécessaires au fonctionnement de l’extension. Préparer sa distribution sur GNOME Extensions sans publier.

Chaque bureau isolé suit la définition, le format et l’échelle de sa propre sortie après déplacement. Contenir le rendu et les effets dans la fenêtre puis dans son écran, hors déplacement. Ne pas étirer ni couper les images à format fixe. Le focus ou le déplacement d’une autre application ne doit pas modifier ce cadrage.

À l’ouverture de chaque session GNOME, reprendre indépendamment les applications Waypipe normales ou isolées, les extensions d’écran et les dispositions enregistrées. L’ordre de démarrage des ordinateurs est libre. Quand seul le poste distant redémarre, le poste resté actif retrouve la liaison autorisée dès le retour du réseau et de la session GNOME déverrouillée. Distinguer une fermeture volontaire d’une session encore en cours d’arrêt et ne pas relancer deux fois le client. Trois postes autorisés sur cinq doivent fonctionner pendant l’absence des autres, puis les deux derniers les rejoindre sans doublons ni nouvelle attribution de droits. Conserver le choix explicite du profil clavier et souris, permettre l’oubli et respecter une fermeture volontaire.

Lors du retrait d’un écran virtuel, regrouper ses fenêtres sur un nouveau bureau dédié sans activer ce bureau ni perturber ceux des autres écrans. L’écran vide ne doit créer aucun bureau. Préserver le fonctionnement de la mosaïque O-Tiling, y compris sur les bureaux jusqu’ici vides. Surveiller aussi les déplacements transitoires au branchement. Conserver la barre en haut sur les nouvelles sorties virtuelles si le principal est ainsi configuré, en respectant les choix par écran. Mesurer séparément la charge de Shell et des tâches de construction avant toute optimisation.

Exemple de recette de bout en bout :

1. Laisser le clavier, la souris, la manette et le moniteur externe connectés au Dell. Conserver le montage RDP existant.
2. Sur le Dell, ouvrir la recherche GNOME et saisir « calculatrice Acer ». La fenêtre distante s’ouvre sur le bureau courant, à côté de Firefox local. La déplacer sur un autre écran sans la relancer.
3. Depuis le menu de l’extension, sélectionner « Acer / Travail ». Retrouver un document déjà ouvert sur l’Acer et poursuivre sa modification. Revenir au Dell par un raccourci de sortie clairement indiqué.
4. Lancer Borderlands 2 sur l’Acer depuis le Dell. Choisir la fenêtre Waypipe déjà éprouvée ou la diffusion Moonlight si l’hôte est prêt. Vérifier le GPU du processus de jeu. En plein écran Waypipe, contenir toute la fenêtre de Borderlands 2 sur le seul moniteur courant et l’adapter automatiquement après déplacement, même entre échelles différentes. Préserver le mode fenêtré. En plein écran isolé avec la rétention activée, capturer au clic, maintenir la rotation même au bord et libérer avec Windows (Super), sans Ctrl manuel. Régler PhysX sur bas et réduire la sensibilité extrême sans modifier les autres applications. Une découpe qui masque une partie du jeu est insuffisante. Contenir les fenêtres flottantes sur un seul écran après dépôt, marges intégrées comprises, et laisser le passage libre pendant le déplacement. Sur le Dell, faire suivre les bureaux aux trois écrans ensemble via le réglage GNOME choisi par l’utilisateur. Vérifier les pratiques GNOME et Fedora et les limites de publication.
5. Débrancher le câble. Afficher l’état réel de chaque connexion. Ne perdre aucune préférence et ne pas basculer implicitement sur Internet.

**Contrat de livraison.** Produire un dépôt compilable, des paquets, des tests, une documentation utilisateur et un rapport de validation. Distinguer « vérifié sur matériel », « validé en simulation », « expérimental », « indisponible ». Ne jamais déclarer une fonction matérielle validée à partir d’un mock. Poursuivre les lots indépendants lorsqu’un appareil manque.

## 2. Situation de référence à préserver

| Élément | Dell, poste de commande | Acer, hôte de calcul |
|---|---|---|
| Modèle | XPS 13 9310 2-in-1, i7-1165G7, 32 Go, Iris Xe | Aspire V5-591G, i5-6300HQ, 8 Go, HD 530 et GTX 950M 2 Go |
| Liaison dédiée | enp0s13f0u1, 192.168.250.1/30 | enp8s0, 192.168.250.2/30 |
| Internet indépendant | dock enp0s13f0u3u2 | Wi-Fi wlp7s0 |
| Session | écran Dell P2217H 1920 × 1080 principal et dalle 1920 × 1200 | Remmina plein écran vers le Dell pour le troisième affichage |
| Logiciels | client SSH, Waypipe, GNOME Remote Desktop en mode extend | SSH guom, Waypipe, Xwayland-Satellite 0.8.3, NVIDIA 580.196.11 |

Le test utilisateur a mesuré 0,354 ms aller-retour moyen sur cinq pings Gigabit. Aucune mesure de latence vidéo ne découle de ce chiffre. Les trois écrans à 100 % corrigent le décalage précédemment observé. Respecter cette configuration. Lire les noms réels à chaque connexion, car les identifiants de sortie peuvent changer. Ne coder en dur ni adresses, ni utilisateurs, ni numéros DISPLAY.

Validé par l’utilisateur : bureau étendu RDP, calculatrice Waypipe, Steam et jeu lancés, OpenGL NVIDIA sur :12 après sélection PRIME. À vérifier : processus et FPS du jeu, audio, manette, capture indépendante, encodeurs, accès Internet. Les deux postes utilisent Throne. Tenir compte d’OpenSnitch, de firewalld et des règles nftables réellement actives. Interdiction de réinitialiser ces politiques.

## 3. Modèle des bureaux et limites

| Objet visible sur le Dell | Propriétaire de la fenêtre | Action |
|---|---|---|
| Bureau local | Mutter du Dell | comportement GNOME habituel |
| Bureau hybride | Mutter du Dell, processus local ou distant | Waypipe pour les nouveaux processus graphiques |
| Carte de bureau Acer | Mutter de l’Acer | activer le bureau sur l’Acer, puis afficher la session via un client |
| Jeu diffusé | Acer | Moonlight est une fenêtre locale affichant la capture Sunshine |

Un espace de travail GNOME et un moniteur sont deux objets distincts. Dans une même session Mutter, un espace est actif à la fois. Plusieurs cartes distantes peuvent rappeler plusieurs bureaux successifs à travers un seul flux. Une fenêtre ouverte avant Waypipe ne peut pas être reprise arbitrairement par ce dernier. Déplacer une fenêtre ne migre pas son processus. Les fichiers restent sur leur machine d’origine.

La première version représente les bureaux distants par des cartes dans un menu dédié, accessibles aussi par la recherche. Option ultérieure : associer chaque carte à un espace local réservé. En entrant dans cet espace, activer la cible et y déplacer l’unique client distant identifié avec certitude. Aucune fausse miniature en direct. Préférer une icône et le nombre de fenêtres. Afficher la date de toute dernière image autorisée. Si des bureaux indépendants simultanés sont exigés, étudier des sessions séparées avec leurs propres applications. Ne pas les présenter comme la session existante.

Depuis chaque écran, comparer les aperçus et miniatures aux fenêtres effectivement affectées par Mutter. Ouvrir la vue ne doit pas déplacer de fenêtre. Distinguer les fenêtres communes des fenêtres propres au bureau et rendre le basculement global accessible sans écraser les choix locaux au démarrage.

## 4. Briques à réutiliser

| Besoin | Premier choix | Rôle, dépendance et repli |
|---|---|---|
| Intégration Shell | GJS, St, Gio, Meta, Shell, GSettings | indicateur, cartes, raccourcis, suivi des espaces. Isoler les API internes dans un adaptateur GNOME 51 |
| Paramètres | GTK4 et libadwaita dans prefs.js | édition des hôtes, permissions, profils. Aucun import GTK dans le processus Shell |
| Recherche | fournisseur GNOME SearchProvider2 externe via Gio.DBus | résultats à la demande. Export .desktop facultatif des favoris |
| Compagnon | Rust stable, Tokio, zbus, serde, tracing, systemd --user | gestion asynchrone, annulation et supervision. Un binaire avec rôles client, hôte et CLI |
| Catalogue | Gio.AppInfo, Gio.DesktopAppInfo, spécifications XDG | RPM et exportations Flatpak. Résolution locale de chaque ID sur l’hôte |
| Transport de commande | OpenSSH, ssh-agent, known_hosts | entrée/sortie standard d’un sous-programme distant fixe, sans serveur TCP applicatif |
| Fenêtres | Waypipe, Xwayland-Satellite, Xwayland | Wayland natif puis compatibilité X11. Tester à part Steam RPM et Flatpak |
| GPU | NVIDIA PRIME, Mesa DRI_PRIME, switcheroo-control facultatif | profils par processus. switcherooctl absent sur l’Acer, aucune dépendance obligatoire |
| Bureau étendu | GNOME Remote Desktop et Remmina existants | préserver la connexion Acer vers Dell |
| Contrôle de session | GNOME Desktop Sharing + Remmina ou FreeRDP | inverse uniquement avec capture sans boucle. Réutiliser les profils existants avec accord |
| Jeux et vidéo | Sunshine côté hôte, Moonlight Qt côté client | gestion native de la vidéo, du son et des entrées. Aucun codec maison |
| Capture avancée | portails ScreenCast / RemoteDesktop, PipeWire, libei selon disponibilité | consentement, sources et entrée distante. Ne développer ce chemin qu’en cas de lacune prouvée |
| Internet | Tailscale existant ou WireGuard déjà configuré | réseau privé, pas d’ouverture publique. Headscale facultatif si autohébergement demandé |
| Secrets | Secret Service, agent SSH, magasins propres aux clients | conserver des références opaques, jamais les secrets en clair |
| Mesures | journal utilisateur, iproute2, nvidia-smi, VA-API, statistiques Moonlight | sondes optionnelles, aucune télémétrie externe |
| Découverte | configuration manuelle puis Avahi/mDNS facultatif | ne jamais faire confiance à un nom annoncé. Vérifier l’identité SSH |
| Fichiers | GVfs SFTP via Nautilus | ouverture explicite de dossiers distants, aucune synchronisation automatique |

Distribuer les applications tierces séparément avec leurs mécanismes officiels. Vérifier les licences des versions retenues, notamment avant toute redistribution. Ne pas intégrer les clients vidéo dans Shell. Geler les versions effectivement testées et conserver Cargo.lock.

## 5. Structure du dépôt et séparation des responsabilités

    extension/        metadata.json, extension.js, prefs.js, schemas/, ui/, adapters/gnome51/
    crates/core/      modèles, politiques, transitions, validation
    crates/daemon/    D-Bus de session, orchestrateur, stockage
    crates/peer/      protocole sur stdin/stdout et pont vers l’agent de session
    crates/cli/       doctor, hosts, apps, workspaces, launch, stop, logs
    crates/backends/  ssh, waypipe, satellite, remmina, sunshine, moonlight
    data/             unités utilisateur, activation D-Bus, SearchProvider2, traductions
    packaging/        RPM, archive extension, installation et retour arrière
    tests/            fixtures anonymisées, intégration, scénarios à deux machines
    docs/             installation, sécurité, limites, dépannage, preuves

Choisir un nom de domaine D-Bus et un UUID GNOME contrôlés par le mainteneur avant publication. Employer provisoirement org.example.DistributedDesktops1. Le service tourne sous l’utilisateur. Le Shell affiche un instantané en cache et transmet les intentions. Aucune attente réseau, lecture disque lourde, commande synchrone ou boucle de capture dans Shell.

enable() enregistre acteurs, actions, signaux et tâches annulables. disable() déconnecte tout, retire les composants et annule les requêtes UI. Une désactivation ne tue pas Steam ni les applications en cours. Un compagnon arrêté donne un indicateur dégradé et une action « Réessayer ». Ne pas télécharger de code à l’exécution. Prévoir une installation compagnon indépendante et vérifier les critères de publication de l’extension.

## 6. Contrat d’interface

D-Bus sur le bus de session uniquement. Interface Manager1, chemin /org/example/DistributedDesktops1. Les méthodes longues rendent immédiatement un identifiant d’opération. Utiliser des structures typées, documenter l’introspection XML et générer des tests de compatibilité.

| Méthode | Entrée | Résultat |
|---|---|---|
| GetSnapshot | révision uint64 | révision et tableau d’hôtes, capacités, états |
| ListApps | hostId, filtre, curseur | page de 100 entrées maximum, curseur suivant |
| ListWorkspaces | hostId | sessionId, révision, cartes ordonnées |
| Launch | hostId, appId, profil, cible locale, requestId | operationId |
| ActivateWorkspace | hostId, sessionId, workspaceId, révision, requestId | operationId |
| OpenView | hostId, mode, sourceId, requestId | operationId |
| Cancel / CloseView | operationId ou viewId | accusé, sans tuer le jeu par défaut |
| RevokeHost | hostId | retrait local et état de révocation distante |

Signaux : HostsChanged, CatalogChanged, WorkspacesChanged, OperationChanged, ViewClosed. Après perte du bus, relire un instantané complet. Le pont Shell hôte applique les actions Meta sur le bon utilisateur et la bonne session graphique. Refuser si session absente, ambiguë ou verrouillée. Aucun bus D-Bus exporté au réseau.

Protocole SSH : lancer un exécutable distant fixe « distributed-desktops peer --stdio ». JSON UTF-8 délimité par ligne, version majeure explicite, 1 Mio par message au maximum, stderr séparé. Exemple :

    {"v":1,"id":"req-41","op":"workspace.activate","session":"s7","revision":12,"workspace":"w3"}
    {"v":1,"id":"req-41","ok":true,"active":"w3","revision":13}

Négocier hello, version, capacités déclarées et permises. Opérations admises : catalog.list, workspaces.list, workspace.activate, app.prepare, status, subscribe. Dédupliquer par hôte et requestId pendant dix minutes. Après interruption d’un lancement, interroger son état avant toute répétition. Retourner UNKNOWN_OUTCOME si indécidable. Délais initiaux proposés : SSH 8 s, action de bureau 3 s, démarrage application 30 s, extension pour Steam jusqu’à 90 s avec progression.

Erreurs stables : HOST_OFFLINE, HOST_KEY_CHANGED, DENIED, SESSION_LOCKED, STALE_WORKSPACE, CAPTURE_LOOP, APP_ALREADY_RUNNING, GPU_UNAVAILABLE, DISPLAY_BUSY, ROUTE_MISMATCH, BACKEND_MISSING, INPUT_UNAVAILABLE. Chaque erreur inclut un texte français, une action possible et un identifiant de diagnostic.

## 7. Appairage, autorisations et réseau

1. Sur chaque machine, lancer doctor en lecture seule. Détecter session, versions, adresse, routage, disponibilité des outils, ressources graphiques, état des services et clients. Masquer identités, clés, titres, IP publiques et numéros de série dans les exports.
2. Sur le Dell, proposer « Ajouter Acer » par adresse ou alias SSH. Comparer l’empreinte à celle affichée localement sur l’Acer. Une clé modifiée bloque la connexion. L’utilisateur choisit séparément lecture du catalogue, accès aux bureaux, activation, démarrage d’applications, capture, contrôle et accès Internet.
3. Distinguer une clé de contrôle restreinte par commande forcée, sans transfert annexe, et le profil SSH Waypipe interactif. Une clé SSH ordinaire du même compte donne potentiellement un shell complet. Ne jamais présenter les filtres de l’interface comme un confinement de cette clé. Pour une délégation à un tiers, exiger un compte isolé et un mécanisme d’autorisation éprouvé. La v1 vise les appareils personnels du même propriétaire.
4. Ne transmettre aucun mot de passe dans argv, fichiers de configuration ou journaux. Ne pas transférer l’agent SSH. Séparer sockets de multiplexage par identité et transport dans XDG_RUNTIME_DIR, permissions privées. Conserver les préférences dans XDG_CONFIG_HOME, les caches dans XDG_CACHE_HOME. Écriture atomique, version de schéma et sauvegarde avant migration.
5. LAN direct par défaut. Vérifier « ip route get 192.168.250.2 » sur le Dell et la route inverse côté Acer. Une politique VPN ou un pare-feu peut encore filtrer le flux. Tester chaque service par son protocole. Ne pas déduire la disponibilité du ping.
6. Sur perte de liaison, passer en état dégradé. Réessayer les lectures avec délais 1, 2, 4, 8, 16 puis 30 secondes et dispersion. Suspendre après cinq minutes. Ne jamais relancer l’application, accepter un certificat ou changer de réseau sans politique explicite. Une rupture Waypipe peut fermer l’application et perdre un travail non sauvegardé. Avertir avant déconnexion.
7. Révocation : fermer les canaux propres au projet, purger les caches et associations locales, guider le retrait de la clé dédiée et de l’appairage Sunshine sur l’hôte. Indiquer « révocation distante en attente » si inaccessible.

## 8. Applications distantes et profils graphiques

Le catalogue est calculé dans la session de l’Acer. Filtrer Hidden, NoDisplay, TryExec et les restrictions de bureau. Un ID est opaque et rattaché à un hôte. Ne jamais copier une commande Exec distante dans un lanceur local. Les favoris locaux invoquent uniquement le CLI avec identifiants validés. Préférer les icônes de thème. Pour une icône distante, limiter taille et dimensions, convertir en PNG dans le compagnon et mettre en cache par empreinte. Refuser chemins arbitraires et fichiers non réguliers.

Pour lancer, préparer sur l’hôte un ticket opaque à usage unique, durée 60 secondes, lié au compte et au profil. Le client Waypipe invoque un auxiliaire fixe avec ce ticket à alphabet limité. Résoudre l’application localement sur l’hôte, avec une liste d’adaptateurs testés et arguments séparés. Ne pas évaluer Exec avec un shell. Respecter les codes de champ XDG. Si D-Bus active une instance existante sur l’écran physique, signaler le conflit. Tester les modes nouvelle instance uniquement lorsqu’ils sont documentés. Ne pas tuer une instance existante.

### Référence de reproduction manuelle

Depuis le Dell pour le premier test :

    waypipe ssh guom@192.168.250.2 gnome-calculator

Puis depuis le Dell pour obtenir le terminal de diagnostic :

    waypipe ssh -t guom@192.168.250.2 bash -i

Dans ce terminal distant seulement, si :12 est libre :

    xwayland-satellite :12 &
    export DISPLAY=:12
    export __NV_PRIME_RENDER_OFFLOAD=1
    export __GLX_VENDOR_LIBRARY_NAME=nvidia
    export __VK_LAYER_NV_optimus=NVIDIA_only
    glxinfo -B
    vulkaninfo --summary
    steam

En production, créer une session supervisée par hôte et profil. Choisir un DISPLAY libre, vérifier le propriétaire du socket, contrôler la disponibilité par une requête X11 bornée et réessayer sur collision. Ne jamais supprimer un verrou inconnu. Garder la session tant que ses clients l’utilisent. Pour les applications se détachant du parent, surveiller le groupe de processus et la session graphique. Ne pas employer de temporisation fixe comme preuve de disponibilité. Ne pas désactiver le contrôle d’accès X11.

Profils : auto, Intel, NVIDIA PRIME, Mesa secondaire. Limiter les variables à chaque processus. Les résultats utilisateur de vulkaninfo listent aussi Intel et llvmpipe malgré NVIDIA_only. Vérifier dans le jeu avec le HUD DXVK lorsque Proton utilise DXVK, puis corréler avec nvidia-smi. Préserver les options Steam existantes et le choix Proton/Linux natif. Prévoir un favori Borderlands 2 via Steam sur l’Acer, identifiant Steam 49520 à vérifier dans la bibliothèque installée. Une instance Steam existante peut absorber le lancement sur le mauvais affichage. Proposer de la fermer manuellement.

Ne pas prétendre associer une fenêtre par le seul PID distant ou son titre. Employer un jeton d’activation si propagé, sinon une corrélation validée par l’utilisateur. En cas d’ambiguïté afficher « Associer cette fenêtre ». Laisser le déplacement manuel disponible. Le son et les manettes ne sont pas garantis par Waypipe. Préférer Moonlight pour les jeux qui les exigent. Pour l’audio seul, étudier un tunnel PipeWire/PulseAudio via SSH avec sortie par application et consentement, sans ouvrir de serveur audio public.

## 9. Import des bureaux réels et prévention des boucles

L’extension de l’Acer énumère les objets Meta.Workspace, suit création, suppression, réorganisation et bureau actif. Attribuer une identité éphémère à chaque objet jusqu’à sa destruction, associée à un identifiant de session. L’index est une position. Après redémarrage, proposer un remappage des favoris par nom et confirmation. Refuser une commande périmée et actualiser la liste. À l’activation, utiliser l’horodatage local de la session hôte et attendre le signal de changement. Ne pas voler le focus si une personne travaille sur l’hôte sans avoir accepté la prise de contrôle.

**Avant toute capture, établir la carte des sources.** Le Dell exporte déjà un moniteur virtuel vers Remmina sur la dalle Acer. Si le Dell affiche à son tour la capture de cette dalle, le flux peut montrer le bureau étendu du Dell ou se reproduire à l’infini. Un changement de bureau de l’Acer peut aussi masquer Remmina et faire disparaître visuellement le troisième écran.

| Situation | Comportement attendu |
|---|---|
| Application dans un bureau hybride | garder Remmina actif et utiliser Waypipe, sans capture du bureau Acer |
| Même session Acer, aucune source isolée | proposer une bascule explicite en mode contrôle. Sortir Remmina du plein écran puis le réduire sur l’Acer avant capture. Prévenir que le troisième écran sera temporairement indisponible visuellement |
| Source indépendante réellement vérifiée | conserver Remmina sur sa dalle, attacher la capture à l’autre sortie et vérifier les changements de bureau, focus, clavier et souris |
| Source ambiguë, changement de moniteur, session verrouillée | suspendre le flux et les entrées, demander une nouvelle sélection. Aucun repli automatique sur l’écran entier |

Pour le prototype de coexistence, évaluer sur l’Acer un moniteur virtuel rendu disponible par le portail si le backend l’annonce, ou une sortie secondaire de test. Vérifier que le moteur de capture voit effectivement cette sortie et peut la sélectionner. Un moniteur virtuel de portail peut être lié au seul client qui l’a créé. Ne pas supposer que Sunshine peut le réutiliser. Tester l’option GNOME des espaces sur le principal uniquement, Remmina sur le secondaire, après accord et sauvegarde de la disposition. Une autre voie à tester est RDP extend sur l’Acer pour contrôler un affichage additionnel de sa session. Cette voie ne garantit pas de retrouver les fenêtres de la dalle physique.

En mode distant, barre persistante avec nom de machine, état contrôle/lecture, sortie et retour local. Prévoir un bouton local de secours même quand le clavier est capturé. Bloquer les transitions récursives par identifiant de session et origine de l’action. Ne pas déplacer automatiquement le client sur l’écran exporté. Si la sélection des sources ne peut être démontrée, garder le mode de bascule. Restaurer Remmina et l’ancienne disposition uniquement si elles correspondent toujours à la configuration sauvegardée.

## 10. Sunshine et Moonlight sur câble et par Internet

**Décision de routage.** Pour une application bureautique locale, préférer Waypipe. Pour une session existante interactive, choisir le client de bureau testé. Pour le jeu, la vidéo ou un accès à forte latence, proposer Sunshine et Moonlight. Toujours montrer l’hôte, le mode et la route avant le lancement. Ne jamais activer le réseau distant par défaut.

### Profil local

1. Vérifier Sunshine sur l’Acer et Moonlight Qt sur le Dell. Préférer un paquet natif compatible si la capture KMS est requise. Avec Flatpak Sunshine, utiliser le portail XDG sous Wayland et les étapes udev de la version installée. Ne jamais accorder automatiquement CAP_SYS_ADMIN. Vérifier les droits d’entrée virtuels.
2. Appairer depuis Moonlight en ajoutant l’adresse dédiée 192.168.250.2. Saisir le PIN dans Sunshine depuis l’Acer. Réserver son interface d’administration à localhost. Désactiver UPnP. Ne pas automatiser l’acceptation ou conserver le PIN.
3. Commencer par une source sans Remmina visible. Valider le bureau, puis Steam et le jeu. Pour l’intégration automatisée, vérifier la syntaxe du CLI Moonlight installé et identifier les applications publiées. Si aucune interface stable n’est disponible, ouvrir le client officiel et guider la sélection. Aucun pilotage fragile de l’interface Web.
4. Partir de H.264, 1080p60 à 25–30 Mbit/s puis ajuster d’après les statistiques. Tester 720p60 puis 720p30 en repli. Essayer VA-API Intel et NVIDIA seulement si un encodage réel réussit. La présence de nvidia-smi ou de CUDA ne prouve pas NVENC. Tester le décodage matériel Dell, le son stéréo et la manette Xbox. Vérifier qu’aucune entrée n’est envoyée deux fois.
5. Distinguer « Déconnecter le flux » et « Quitter le jeu ». L’arrêt du jeu demeure une action explicite. Respecter les sauvegardes et demander confirmation si le client risque de fermer la session.

### Profil Internet privé

- Prévoir le Dell en déplacement et l’Acer à domicile, ainsi que l’ajout ultérieur d’un autre client. L’Acer doit disposer d’une liaison Internet autonome, d’une session graphique autorisée et d’une source capturable lorsque le Dell quitte le réseau. Ne pas désactiver le verrouillage automatique pour contourner cette exigence.
- S’appuyer sur un réseau Tailscale existant ou WireGuard administré par le propriétaire. Avec Tailscale, contrôler les règles d’accès par appareil et utilisateur et vérifier le trajet par tailscale status et tailscale ping. Une liaison relayée DERP peut dégrader le jeu. Afficher « direct », « relais » ou « inconnu » avec mesure horodatée.
- Ajouter manuellement l’adresse privée du pair dans Moonlight. Lier cette adresse à la même identité vérifiée. Limiter au pair autorisé, à l’interface privée et aux ports réellement nécessaires au profil installé. Garder SSH et RDP distincts et optionnels. Aucune redirection sur la Freebox. Aucune exposition de l’administration Sunshine, même au réseau privé distant.
- Vérifier les routes dans les deux sens avec Throne et les journaux de pare-feu. Ne pas modifier le kill switch. Si le réseau privé est incompatible avec la politique du poste, bloquer ce mode avec explication. Ne jamais utiliser une IP publique de secours.
- Tester réellement depuis un autre accès Internet. Commencer à 720p60, 8–12 Mbit/s H.264. Garder une marge sur le débit montant mesuré de l’hôte. Dégrader d’abord le débit puis la résolution. Afficher pertes, gigue, latence réseau, décodage et images perdues si disponibles. Un changement nécessitant une reconnexion doit être annoncé.
- En cas de retour du câble, proposer de revenir au LAN. Une adresse atteignable ne suffit pas pour autoriser un changement d’appareil. Tester révocation, expiration de clé et perte d’Internet. Le fonctionnement direct doit rester possible hors ligne.

## 11. Expérience utilisateur et profils

Menu supérieur « Ordinateurs » avec état, type de trajet, bouton de reconnexion et actions « Applications », « Bureaux », « Jouer », « Fermer la vue ». Présenter des libellés accessibles au clavier, compatibles avec thème clair/sombre et lecteurs d’écran. L’état ne dépend jamais seulement de la couleur. Traductions française et anglaise, chaînes gettext. Les commandes locales ordinaires restent locales. Seul un favori ou un choix explicite lance une application à distance. Ne pas intercepter globalement les clics du Shell.

Préférences par machine, exportables sans secret. Exemple TOML de départ :

    schema = 1
    [hosts.acer]
    label = "Acer"
    ssh_alias = "acer-direct"
    lan_address = "192.168.250.2"
    local_interface = "enp0s13f0u1"
    wan_enabled = false
    allow_fallback = false
    thumbnails = false
    desktop_mode = "switch"
    [hosts.acer.game]
    preferred = "waypipe"
    alternative = "moonlight"
    gpu = "nvidia-prime"
    resolution = "1920x1080"
    fps = 60
    bitrate_mbps = 25

Le profil décrit une intention. Les droits restent vérifiés par l’hôte. Ne pas charger de script depuis un profil. Prévoir plusieurs hôtes avec mêmes noms d’applications, différents comptes et identités distinctes. Sur deux demandes concurrentes de contrôle d’une session, afficher le titulaire et refuser le second contrôle sans transfert explicite.

## 12. Plan de réalisation autonome

Chaque lot doit laisser le projet utilisable. Consigner dans STATUS.md les commandes exécutées, versions, résultats, risques, blocages et prochain test reproductible. Écrire une courte décision d’architecture pour toute dépendance supplémentaire. Ne pas attendre la disponibilité du WAN pour terminer les lots locaux.

| Lot | À livrer | Condition de sortie |
|---|---|---|
| 0. Inventaire | doctor --json, inventaire anonymisé, simulateur de deux hôtes, sauvegarde des préférences ciblées | aucune modification sur les postes |
| 1. Prototype critique | essais Waypipe, source de capture Acer et boucle, activation de deux bureaux tests, Sunshine local | consigner preuves, limitations et solution de repli avant développement de la vue avancée |
| 2. Socle | service utilisateur, CLI, protocole, contrôle d’identité et permissions, reconnexion | tests hors ligne, rejet de clé changée et messages invalides |
| 3. Applications | catalogue, recherche, favoris, Waypipe, X11, GPU | calculatrice et jeu lancés depuis le Dell, pas d’instance dupliquée |
| 4. Bureaux | extension des deux côtés, cartes, activation et vue distante | changement vérifié sur l’Acer et retour Dell, aucune récursion |
| 5. Streaming | Moonlight local, profils vidéo, son et manette | session réelle, mesures et déconnexion sans fermeture involontaire |
| 6. Internet | réseau privé facultatif, diagnostics, qualité et révocation | accès externe vérifié ou marqué non testé, aucune ouverture publique |
| 7. Intégration avancée | associations avec espaces locaux, miniatures autorisées, expérimentation de coexistence | refus propre si une capacité manque, aucun paramétrage forcé |
| 8. Livraison | RPM, ZIP GNOME, documentation, tests, restauration | installation propre, mise à niveau, désactivation et désinstallation testées |

## 13. Recette et mesures

| Test | Manipulation | Résultat requis |
|---|---|---|
| T01 | désactiver puis réactiver 20 fois l’extension | un seul indicateur, aucune accumulation de signaux ou raccourcis |
| T02 | hôte éteint pendant une recherche | Shell réactif, catalogue identifié comme cache, aucune attente réseau bloquante |
| T03 | nom d’application contenant guillemets, espaces ou métacaractères | libellé inerte, aucun lancement arbitraire |
| T04 | lancer deux fois le même ticket après déconnexion | pas de second lancement automatique |
| T05 | autre processus occupe :12 | conserver ce processus et attribuer un autre affichage |
| T06 | lancer calculatrice, Steam et jeu, trois écrans à 100 % | fenêtres manipulables, image centrée, pointeur aligné et GPU du jeu documenté |
| T07 | essai facultatif à 125 % sur le Dell | avertir si défaut, restaurer 100 % avec accord, aucune correction forcée |
| T08 | déplacer et supprimer un espace Acer après énumération | actualiser et refuser toute ancienne référence ambiguë |
| T09 | ouvrir trois cartes successivement | trois changements confirmés, un seul client actif, retour Dell accessible |
| T10 | Remmina plein écran sur source candidate | avertissement avant capture, repli sûr, test de restauration |
| T11 | verrouillage, débranchement ou extinction d’un écran | capture et contrôle suspendus sur ambiguïté, aucune fuite de nouvelle source |
| T12 | changement de clé SSH, permission révoquée ou ticket expiré | refus explicite, aucun contournement |
| T13 | câble retiré en pleine session, Wi-Fi actif | pas de bascule Internet automatique, état fidèle, avertir si application perdue |
| T14 | deux machines même nom, deux catalogues Steam | sélection par identité, aucun mélange de préférences |
| T15 | LAN sans Internet, VPN actif | composants locaux disponibles selon politiques, aucun besoin de service cloud pour le socle |
| T16 | Moonlight en LAN puis WAN sur réseau distinct | rapport par trajet avec audio, saisie, manette, définition et stabilité |
| T17 | désinstallation en présence d’un profil Remmina existant | profil, clés, pare-feu, VPN et applications externes préservés |
| T18 | retour de veille du Dell pendant une mise à jour des espaces | réinventaire, aucune activation sur mauvaise session |

Objectifs de conception à mesurer, sans promettre de FPS : retour visuel d’une action en moins de 150 ms au p95 depuis le cache, aucune opération réseau sur le thread Shell, aucun flux vidéo au repos, liste de 1000 applications paginée. Mesurer sur 30 actions et une session de 30 minutes. Comparer CPU, RAM, GPU, VRAM, débit et pertes au repos, sous Waypipe, puis en streaming. Séparer FPS du jeu, images reçues et latence réseau. Ne pas assimiler ping et délai d’affichage.

Automatiser formatage et lint Rust/GJS, tests unitaires des profils et transitions, tests de contrat JSON et D-Bus sous bus isolé, intégration SSH en environnement jetable, session GNOME imbriquée quand disponible. Les tests GPU et manette exigent les postes physiques. Captures de preuve uniquement sur bureaux de test sans données privées.

## 14. Installation, exploitation et retour arrière

Fournir make check, make build, make package, make install-user et make uninstall-user ou équivalents documentés. Les commandes de test ne changent pas la configuration du poste réel. Un mode dry-run détaille fichiers, services et permissions avant installation. Utiliser le paquet de l’extension uniquement pour GNOME 51 jusqu’à validation d’autres versions. Vérifier les dépendances sans installer automatiquement pilote, VPN ou service exposé.

Le CLI doit proposer doctor, hosts list, apps list, workspaces list, launch, view, disconnect et diagnostics export. Journaliser code d’erreur, durée, version et backend. Titres, saisies, secrets, captures et commandes utilisateur exclus par défaut. Ne pas lire le contenu des documents distants pour diagnostiquer.

Prévoir trois niveaux de retour arrière : désactiver l’interface, arrêter les seules vues gérées, retirer les composants du projet. Conserver les préférences par défaut à la désinstallation et proposer une purge distincte. Restaurer uniquement les clés modifiées par le projet si leur valeur n’a pas changé entre-temps. Ne pas arrêter un processus extérieur à l’unité gérée. Ne pas supprimer les configurations Remmina, Steam, Waypipe, Sunshine, Moonlight, Throne ou OpenSnitch.

Livrer README.fr.md, SECURITY.md, ARCHITECTURE.md, STATUS.md, guide utilisateur, guide de dépannage, matrice des capacités, contrats D-Bus et JSON, exemples de profils, cahier de recette rempli, liste des licences, paquets et empreintes SHA-256. Documenter toute limite résiduelle en première page. La publication sur un dépôt public, un magasin ou un serveur externe est hors mission.

## 15. Références techniques à consulter et à versionner

Vérifier chaque commande sur les versions locales. Les références en ligne évoluent. Conserver dans le dépôt la date et la révision testée.

- [GNOME, comportement des espaces et moniteurs](https://help.gnome.org/gnome-help/multitasking-workspace-behavior.html) · [Mutter, Meta.Workspace](https://gnome.pages.gitlab.gnome.org/mutter/meta/class.Workspace.html)
- [GJS et bonnes pratiques](https://gjs.guide/extensions/review-guidelines/best-practices.html) · [SearchProvider2](https://developer.gnome.org/documentation/tutorials/search-provider.html)
- [GNOME Remote Desktop](https://github.com/GNOME/gnome-remote-desktop/blob/main/docs/configuration.md) · [Remmina](https://remmina.org/)
- [Waypipe](https://gitlab.freedesktop.org/mstoeckl/waypipe) · [Xwayland-Satellite](https://github.com/Supreeeme/xwayland-satellite) · [positionnement des fenêtres](https://github.com/Supreeeme/xwayland-satellite/discussions/68)
- [NVIDIA PRIME](https://download.nvidia.com/XFree86/Linux-x86_64/545.29.06/README/primerenderoffload.html) · [Mesa](https://docs.mesa3d.org/envvars.html) · [DXVK](https://github.com/doitsujin/dxvk)
- [Portail ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) · [RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html)
- [Sunshine, installation et services](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) · [Moonlight Qt](https://github.com/moonlight-stream/moonlight-qt) · [guide d’installation Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide)
- [Tailscale, relais DERP](https://tailscale.com/docs/reference/derp-servers) · [WireGuard](https://www.wireguard.com/quickstart/) · [OpenSSH](https://man.openbsd.org/ssh)
- [Desktop Entry](https://specifications.freedesktop.org/desktop-entry-spec/latest/) · [zbus](https://docs.rs/zbus/latest/zbus/) · [systemd utilisateur](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
