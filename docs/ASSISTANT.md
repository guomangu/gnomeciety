# Ordinateurs · passer à la version 0.12.39

Pour utiliser la dalle physique de l’autre ordinateur, voir [le partage sans vidéo](PARTAGE_ENTREES.md).

## Fenêtre déjà ouverte sur le poste distant

Sur les deux machines, utiliser la version 0.12.39 et rouvrir la session GNOME après mise à jour. Dans le profil du poste distant, autoriser le catalogue, le lancement Waypipe et **Ouvrir le client de diffusion**. Le poste distant doit autoriser le lancement. Pour la détection des fenêtres hors Steam, autoriser aussi la lecture des bureaux et le partage de leur liste sur le poste distant.

1. Sur le Dell, ouvrir **Ordinateurs → Acer → Applications**, puis choisir Steam ou une autre application.
2. Si Steam est actif ou si GNOME reconnaît une fenêtre de l’application ordinaire, le compagnon propose de partager une fenêtre. Pour éviter tout nouveau lancement, activer **Fenêtre déjà ouverte uniquement**. Utiliser cette option pour une partie déjà lancée, un raccourci spécialisé, ou si la détection est incertaine. Si le commutateur est absent, vérifier les versions et les autorisations avant de continuer.
3. Choisir **Normal · Waypipe** pour une fenêtre redimensionnable ou **Compatibilité accrue** pour un affichage isolé en plein écran.
4. Sur l’Acer, sélectionner dans le portail GNOME **uniquement la fenêtre voulue**, par exemple la bibliothèque Steam. Le portail peut montrer plusieurs applications. Le logiciel ne vérifie pas l’identité de celle que vous choisissez. Éviter toute fenêtre de retour Remmina. Annuler si la source est ambiguë.
5. Fermer la visionneuse ou arrêter le partage sur l’Acer. L’application d’origine reste ouverte sur l’Acer.

Le partage est une image en direct, en lecture seule, sans son ni transfert de souris ou de clavier. La capture ne déplace pas le processus vers Waypipe. Pour piloter la session existante, utiliser Remmina après vérification de la source. Pour jouer au moyen de la capture relative de souris, utiliser le profil de lancement du jeu isolé.

Le mode de partage requiert sur l’hôte le portail GNOME, PipeWire, GTK 4 et les composants GStreamer `pipewiresrc`, `videoconvert`, `gtk4paintablesink`. Vérifier avec `gst-inspect-1.0` pour chacun. Le lancement Waypipe conserve ses exigences habituelles. Si le portail est refusé, si le flux est un moniteur ou si plusieurs sources sont renvoyées, le partage est abandonné. Une demande transmise ne confirme pas que la fenêtre est déjà affichée.

## Voir · Remmina

Le menu de l’ordinateur ouvre le profil RDP local qui correspond à son IPv4 sur le réseau local. Avec une source isolée déclarée dans ce profil d’ordinateur et le même identifiant dans Réglages, le clic demande la connexion. Cet identifiant est une déclaration manuelle et ne choisit pas un écran dans RDP. Effacer la déclaration si la disposition change.

Sans concordance, le clic ouvre la fiche Remmina. Avant de choisir **Connexion**, vérifier la cible et masquer le retour vidéo sur l’autre machine pour éviter une boucle. Si aucun profil ne correspond, Remmina propose une fiche RDP préremplie. En cas de doublon, corriger les profils manuellement. Cette commande ne change ni les mots de passe ni les droits et ne lance pas la connexion inverse du menu Écrans. La fermeture d’une session RDP reste manuelle dans Remmina.


Dans les exemples, Dell désigne le poste d’affichage et Acer le poste distant. Remplacer les noms, comptes, adresses et interfaces fictifs par ceux des deux postes. Lancer les commandes du projet à la racine du dépôt.

## Bureau isolé par application

Sur le poste d’affichage sous GNOME Wayland, mettre à jour le compagnon et l’extension, puis rouvrir la session. Vérifier la présence de `kwin_wayland`, `dbus-run-session` et `waypipe`. Certaines applications X11 ont aussi besoin de `xwayland-satellite`.

Dans **Ordinateurs → poste distant → Applications**, sélectionner le logiciel autorisé. Le catalogue propose deux lancements.

- **Normal · Waypipe** ouvre la fenêtre directement sur le bureau local avec les réglages habituels.
- **Compatibilité accrue · plein écran isolé sans MangoHud** ouvre un bureau KWin en plein écran sur un seul moniteur. Waypipe y regroupe les fenêtres qui utilisent le même affichage. L’application reste libre de dimensionner sa fenêtre dans ce bureau. Le profil de jeu reconnu demande aussi le [plein écran au jeu](#plein-écran-sur-un-seul-moniteur).

Les deux modes demandent H.264 à chaque nouveau lancement. Les deux postes doivent disposer de Waypipe avec vidéo. Vérifier `waypipe --version` et la ligne `video: true`. Waypipe 0.11.2 peut encoder les tampons DMA-BUF compatibles. Les autres données restent sur le transport habituel. La demande H.264 ne garantit ni un débit maximal, ni un encodage matériel, ni la compression de chaque image.

Avant de changer de mode, enregistrer le travail et fermer manuellement les instances distantes. Une application à instance unique pourrait réutiliser un processus déjà ouvert. Le menu ne ferme jamais Steam. L’isolation concerne uniquement l’affichage. Les programmes utilisent toujours le compte distant et une coupure peut les fermer.

Le compagnon local désactive MangoHud dans l’environnement de KWin et transmet des options fixes à `env` avant le lancement distant, sans changer le format du ticket. Cela ne réécrit pas les options Steam, les scripts tiers ni les réglages d’une application qui réactive explicitement la surcouche.

Si le second choix est indisponible, vérifier la version locale, KWin et les dépendances. Le compagnon doit annoncer `app.isolated` et `app.safe` pour une application ordinaire, ou `game.modes` et `game.isolated` pour le profil de jeu reconnu. Aucun repli automatique vers le lancement normal.

Pour comparer en ligne de commande, remplacer l’alias et l’identifiant par ceux du catalogue et fermer l’application entre les deux essais.

```sh
distributed-desktops launch mon-poste org.gnome.Calculator.desktop
distributed-desktops launch mon-poste org.gnome.Calculator.desktop --target app-isolated
```

## Bureau étendu et fenêtres hors écran

Le correctif s’exécute dans GNOME Shell sur le poste qui crée le moniteur virtuel. Le placement du jeu est géré sur le Dell. Pour corriger aussi un débordement du jeu dans son bureau isolé, [installer le même RPM 0.12.39 sur les deux postes](#installer-le-même-rpm-sur-les-deux-postes). Après fermeture du jeu et reconnexion, vérifier la version chargée dans Mon identité.

1. Choisir **Ordinateurs → Acer → Étendre l’écran**. Garder le décalage vertical habituel.
2. Activer **Ordinateurs → Écrans → Garder les fenêtres sur un seul écran**. Déplacer une fenêtre flottante entre deux écrans. Elle doit passer librement pendant le glissement puis se ranger sur un seul écran environ 420 ms après le dépôt. Tester aussi une fenêtre plus grande que la destination.
3. La zone utile du moniteur limite le cadre et réserve la place des marges intégrées au tampon client (jusqu’à 64 pixels logiques par bord). Pas de découpage. Les dimensions minimales, la mosaïque, les fenêtres plein écran et les ombres indépendantes ajoutées par d’autres extensions peuvent limiter cet ajustement. **Ramener la fenêtre dans l’écran** reste disponible pour les fenêtres récupérables.
4. Vérifier le retour sur un écran physique, la sortie de l’aperçu et les changements de disposition. La règle respecte le mode miroir et ne modifie pas les préférences du gestionnaire de mosaïque.

## Vérifier le Shell et lancer Borderlands 2

Depuis le dossier du projet sur le Dell, lancer `make install-rpm && make check-rpm` puis rouvrir la session GNOME. Pour une première installation, [équiper les deux postes](#installer-le-même-rpm-sur-les-deux-postes). Le Dell fournit le coin actif et le diagnostic. L’Acer traite le raccourci du jeu.

1. Sur le Dell, vérifier **Mon identité → Version locale**. La ligne **Extension chargée dans GNOME** doit indiquer 0.12.39. Si O-Tiling est actif, vérifier que la ligne lui attribue le placement.
2. Laisser le pointeur un quart de seconde dans les trois pixels du coin supérieur gauche du moniteur externe. Le secours respecte le réglage GNOME des coins actifs, le plein écran, le verrouillage et les glissements. Pour le désactiver, utiliser **Ordinateurs → Options → Aperçu au coin supérieur gauche**.
### Plein écran sur un seul moniteur

Pour le Dell avec plusieurs écrans, choisir **Ordinateurs → Acer → Applications → Borderlands 2 → Compatibilité accrue · plein écran isolé sans MangoHud**. Enregistrer les parties et quitter Steam sur l’Acer avant le lancement. Le profil de jeu sous KWin a été validé en partie avec le compagnon 0.12.10 sur le Dell et 0.12.8 sur l’Acer. Vérifier le nouveau parcours après mise à jour des deux postes. En cas d’action absente, vérifier la version de l’extension, la session Wayland, les droits de lancement et la présence de `kwin_wayland`, `dbus-run-session`, `waypipe` et `xwayland-satellite` sur le Dell.

Le compagnon démarre KWin dans une fenêtre GNOME avec un seul écran virtuel interne, puis Waypipe dans cet environnement. Le lancement du jeu demande la taille observée si la racine X11 et la sortie unique Wayland concordent. Sinon il conserve le profil initial 1920 × 1080. Le moteur peut ignorer cette demande. Ce mode demande H.264 et désactive MangoHud pour le lancement. Les options personnelles de Steam restent actives. Une consommation réseau supérieure est possible. Vérifier `video=h264 mode=isolated` dans `distributed-desktops logs`. Lancer le jeu depuis une instance Steam déjà ouverte en mode direct ne bascule pas cette instance vers le profil isolé.

Vérifier les quatre coins de l’image, les clics et Alt + Tab. Pour déplacer la fenêtre KWin, utiliser **Super + Maj + flèche** dans la direction du moniteur si les raccourcis GNOME sont ceux par défaut. Contrôler l’image après déplacement, notamment vers la dalle à 250 %. Les actions GNOME basées sur le titre DX9, dont le rappel du jeu, les barrières du pointeur et la prolongation de la désactivation de la dalle, ne voient pas la fenêtre interne. Quitter le jeu puis Steam avant de fermer le compositeur. En cas de fenêtre noire, choisir **Normal · Waypipe** pour retrouver le profil fenêtré 1280 × 720 après fermeture de la session de jeu.

Pour une application ou un jeu en **Compatibilité accrue**, déplacer le bureau isolé en plein écran puis terminer le geste. Le poste d’affichage recalcule la taille sur la sortie d’arrivée dès que sa largeur, sa hauteur ou son échelle diffère. Le simple passage de la souris sur une autre sortie ne déplace aucune fenêtre. Vérifier les quatre coins, les clics et le retour de focus après un trajet aller-retour entre deux écrans à 100 % de tailles différentes puis vers la dalle à 250 %. Sur la dalle 3840 × 2400 de la recette, GNOME fournit 1536 × 960 unités logiques. Le mode physique est déjà en pixels.

En cas de zoom persistant ou de mauvais placement, choisir **Ordinateurs → Options → Ramener le jeu isolé sur l’écran principal**. Cette commande de secours replace la fenêtre du jeu identifié et demande un seul cycle de sortie puis de retour en plein écran. La disposition des écrans et leurs échelles restent inchangées.

### Débordement du jeu dans le bureau isolé

En 0.12.39, à sa première apparition en plein écran, un jeu isolé reconnu rejoint le moniteur principal défini dans GNOME. Il peut ensuite être déplacé. Les autres applications conservent leur emplacement initial. La fenêtre isolée reste limitée à son écran pendant le retour automatique au plein écran ou la commande de retour manuel sur l’écran principal. Le découpage est suspendu pendant un déplacement manuel et dans l’aperçu. Il ne modifie pas les pixels produits à l’intérieur du bureau distant.

Depuis la version 0.12.17, l’extension du poste d’affichage adapte la fenêtre KWin aux changements d’échelle. Avec **les deux compagnons en 0.12.39**, le ticket de lancement du jeu isolé active aussi une vérification sur le poste distant. Un hôte plus ancien conserve le lancement sans cette protection.

Si les dimensions de la racine X11 et de la sortie Wayland divergent, le compagnon suspend la correction. Réduire uniquement le jeu dans un bureau X11 trop grand peut laisser des bandes noires. Après stabilisation et accord des deux dimensions, le compagnon distant peut réduire une fenêtre X11 qui dépasse le mode physique de l’unique sortie Wayland (`wl_output` version 4). Seul le jeu actif en plein écran, identifié par sa classe, son processus Steam et son affichage, est concerné. Si le cadre est correct mais que l’image déborde, le compagnon peut aussi réduire la surface de rendu unique alignée sur ce cadre. Si au moins un axe s’agrandit, y compris en portrait, le compagnon peut agrandir une seule fois le même enfant aligné qui occupait tout le cadre avant le changement et qui conserve exactement son ancienne taille. Le nouveau cadre doit déjà correspondre au mode de sortie stabilisé. Les enfants décalés et les réglages des moniteurs GNOME restent intacts. Cette correction ne peut pas redresser une image que le jeu rend déjà trop petite dans une fenêtre aux bonnes dimensions.

### Caméra en plein écran isolé

Sur le Dell, activer **Ordinateurs → Options → Jeux · retenir la souris**, puis lancer le plein écran isolé. Entrer en partie et faire un clic gauche complet au centre du jeu. La demande de capture part au relâchement du bouton, si le pointeur est resté dans la fenêtre. Si GNOME ouvre une demande sur les raccourcis, choisissez selon vos préférences puis refaites un clic complet dans le jeu. Après un transfert d’écran, la capture peut se libérer. Refaites alors un clic dans le jeu. Si la notification « KWin n’a pas confirmé la capture de la souris » apparaît, replacer le pointeur au centre et refaire un clic complet. Déplacer la souris dans les deux axes et vérifier que la caméra peut continuer à tourner au-delà de la largeur d’un écran. Les clics suivants doivent conserver la capture. Appuyer sur **Windows (Super)** pour retrouver le pointeur. Recliquer dans le jeu pour reprendre. Tester aussi le retour au jeu après Alt + Tab.

Pour un lancement depuis Steam, activer aussi **Capturer la souris en mode isolé** dans la fiche Steam avant de choisir Compatibilité accrue. Laisser « Fenêtre déjà ouverte uniquement » désactivé. Le raccourci Borderlands 2 reconnu demande directement le profil jeu.

Le RPM 0.12.39 utilise le [module privé KWin 6.8.4](../native/README.md). En son absence, le contrôleur peut demander Ctrl droit sur un KWin authentifié et reconnu. Dans le journal utilisateur, chercher DD_POINTER_READY au démarrage, DD_POINTER_LOCKED au verrouillage, DD_POINTER_RELATIVE au premier mouvement et DD_POINTER_FREE à la libération. La réception par KWin ne garantit pas encore la rotation sous Proton.

En cas de fermeture de session lors de l’extension d’écran RDP, consulter [l’incident EIS](../STATUS.md). Éviter toute nouvelle tentative sur une session contenant du travail non enregistré.

Sur l’Acer, dans le dossier WillowGame/Config du préfixe Proton 49520, vérifier après fermeture du jeu `PhysXLevel=0` dans la section SystemSettings de WillowEngine.ini. Pour l’essai de sensibilité après rotation excessive à 6,0, `MouseSensitivity=0.6` et `bEnableMouseSmoothing=false` dans Engine.PlayerInput de WillowInput.ini. Le profil du jeu peut imposer des préférences différentes. Vérifier le niveau PhysX et la vitesse réelle en partie. Ces réglages sont locaux au jeu et le paquet du Dell ne réécrit pas les fichiers à chaque lancement.

### Clavier du Dell dans le jeu

Attendre que le menu soit interactif. Cliquer dans le jeu puis vérifier Échap et Espace avec le clavier connecté au Dell. La session isolée de test utilise un clavier X11 américain. Les liaisons W, A, S et D par défaut correspondent aux positions physiques Z, Q, S et D sur un clavier français. Vérifier séparément la navigation et les déplacements. Une liaison fonctionnelle dans Steam ou dans un client de test ne garantit pas le focus de la fenêtre du jeu.

### Une fenêtre visible sur plusieurs bureaux

Dans **Paramètres → Multitâche → Plusieurs écrans**, choisir les espaces de travail sur tous les écrans pour les faire basculer ensemble. Pour revenir au comportement initial du Dell, choisir l’écran principal uniquement. Une fenêtre explicitement épinglée à tous les bureaux peut encore être visible partout. Pour XWayland, `xprop _NET_WM_DESKTOP` suivi d’un clic permet de distinguer un index commençant à zéro de 4294967295 (tous les bureaux). Dans **Ordinateurs → Écrans**, sélectionner **Étendre les bureaux à tous les écrans**. Avec V-Shell en mode isolé, rouvrir Écrans et choisir aussi **V-Shell · Rétablir le changement global**. Sans cette seconde action, les fenêtres du secondaire peuvent permuter entre bureaux. Pour revenir au mode isolé, choisir le changement sur le moniteur courant dans les préférences de V-Shell. Ces choix sont persistants et concernent la session locale entière. L’ouverture du menu seule ne change rien.

Si V-Shell 125 tente d’animer des étiquettes masquées, le menu propose de désactiver leur survol. Cette commande laisse les étiquettes masquées. Pour réactiver le survol, activer d’abord les étiquettes dans V-Shell. Les cartes distantes comptent uniquement les fenêtres propres à chaque bureau à partir de la version 0.12.38 du poste distant.

Pour Codex sur le moniteur virtuel, utiliser au besoin `distributed-desktops window-tools fit-codex` sur le Dell. La commande déplace la fenêtre XWayland unique et assouplit sa taille minimale pour la session courante. Voir les [mesures sur le Dell](AUDIT_UX.md).

### Profils 0.12.39 et souris

1. Sur l’Acer, ouvrir les préférences de l’extension, **Réglages → Sur cet ordinateur**. Pour aligner les quatre champs vidéo du préfixe Proton par défaut sur le profil demandé, activer **Synchroniser la résolution des jeux compatibles sur ce poste**. Elle est facultative. La première modification conserve une copie de WillowEngine.ini dans `~/.local/state/distributed-desktops/WillowEngine-before-profiles.ini.bak`. Pour annuler, fermer le jeu et Steam, désactiver le réglage puis rétablir les champs vidéo depuis cette copie sans écraser les autres préférences.
2. Sur le Dell, les deux actions spécifiques sont accessibles uniquement en ligne de commande avec `distributed-desktops window-tools exclude-blur` et `distributed-desktops window-tools float-game`. Les deux actions ciblent uniquement la classe steam_app_49520 et le titre DX9. Pour annuler, retirer ces deux règles dans les préférences des extensions concernées. Reconnecter la session après modification d’O-Tiling. L’ajustement ponctuel Codex requiert xprop, libX11, une seule fenêtre Codex XWayland normale et un seul moniteur virtuel. Il ne change pas Smart Gaps.
3. Enregistrer les parties et quitter Steam sur l’Acer. Garder les écrans actifs pour vérifier le déplacement. La désactivation temporaire de la dalle interne dans **Ordinateurs → Écrans** reste facultative pour isoler un problème de rendu à échelles mixtes.
4. Dans **Acer → Applications → Borderlands 2**, choisir **Normal · Waypipe** (fenêtre 1280 × 720) ou **Compatibilité accrue** (plein écran isolé). Si Steam Cloud attend une décision, examiner sa fenêtre. Pour le jeu déjà ouvert en mode direct, choisir **Afficher le jeu**.
5. En mode direct seulement, **Ordinateurs → Options → Jeux · retenir la souris** active les barrières. Alt + Tab libère temporairement le curseur, **Super + Maj + F11** désactive la protection. En mode isolé, utiliser le clic et la touche Windows.

Ne pas enchaîner les bascules plein écran si la taille oscille. Vérifier la stabilité avec le jeu au premier plan.

Sur le moniteur virtuel, sélectionner une fenêtre normale puis ouvrir **Ordinateurs → Écrans**. Les commandes Réduire, Agrandir ou Restaurer et Ajuster à la zone utile dépendent de son état. Utiliser le raccourci O-Tiling indiqué pour rendre la fenêtre flottante, puis **Centrer à 80 %**. Vérifier les boutons natifs et le redimensionnement par les bords. Comparer avec la même fenêtre en mosaïque.

Pour conserver un diagnostic sur le Dell après reconnexion depuis le dossier du projet, utiliser les commandes suivantes.

```sh
mkdir -p build
make check-rpm
distributed-desktops doctor --bridge | tee build/bridge-01215.json
distributed-desktops waypipe-check acer | tee build/waypipe-01215.json
```

Dans `runtime`, attendre `status=ok`, `o_tiling=active` et `delegated=true` si O-Tiling est actif. Le champ général `ready` vérifie la lecture des bureaux, indépendamment de la délégation. Un champ `borderlands_shortcut` nul indique un diagnostic distant trop ancien.
Si Steam indique une partie active sans fenêtre, relever `game_launcher` (Launcher.exe associé au jeu), `game_session` (au moins un processus marqué 49520), `game_recent_add` et `game_recent_exit` (début ou fin de suivi d’au moins un processus dans les cinq dernières minutes). Un processus auxiliaire peut suffire. Une valeur nulle signifie que la sonde ne fournit aucune preuve. Une fin de suivi seule ne prouve pas un plantage.

## Fenêtres Waypipe sur plusieurs écrans

Le placement est géré sur le poste qui affiche les fenêtres (Dell). Enregistrer le travail et quitter les applications importées avant la mise à jour.

**Avec O-Tiling** — Ouvrir **Ordinateurs → Acer → Fenêtres Waypipe**. La mention **Placement et taille gérés par O-Tiling** signale que le réglage automatique de notre extension est suspendu. La priorité s’applique tant que l’extension O-Tiling est active, même en mode flottant. L’activation annule aussi les ajustements en attente. Les commandes manuelles restent disponibles et la configuration des moniteurs reste indépendante.

**Sans O-Tiling** — Après désactivation complète de l’extension O-Tiling, les fenêtres ouvertes sont réexaminées automatiquement. Ouvrir une application depuis le menu. Si sa fenêtre dépasse la zone de travail, elle est réduite proportionnellement. Déplacer la fenêtre à la souris ou par raccourci vers un autre écran. L’ajustement intervient après le relâchement. Un retour vers un écran plus grand permet de retrouver la taille précédente. Un redimensionnement manuel remplace cette préférence pour la fenêtre en cours.

GNOME conserve la gestion des fenêtres maximisées, en plein écran, des dialogues et des fenêtres non redimensionnables. Une application peut imposer une taille minimale. Si le compagnon ne reconnaît pas la connexion locale, utiliser **Fenêtres Waypipe → Associer une fenêtre** pour désigner explicitement celle à ajuster.

## Déjà associé

Installer le [même RPM sur les deux postes](#installer-le-même-rpm-sur-les-deux-postes), puis rouvrir les deux sessions GNOME. Conserver profils et clés. Les anciennes versions peuvent encore piloter les bureaux mais ne gèrent pas la nouvelle demande d’écran ni tous les lanceurs.

### Reconnexion automatique

Une fois les deux postes associés, ouvrir **Ordinateurs → Écrans** dans le panneau supérieur. Ces deux accords sont facultatifs et indépendants de l’autorisation de lancer Remmina.

1. **Sur le poste écran (Acer)**, conserver un unique profil Remmina RDP enregistré vers l’adresse privée du Dell (port par défaut, 3389 ou 3390). Vérifier le certificat et enregistrer le mot de passe dans le trousseau avec le module Secret de Remmina. L’identifiant doit correspondre au partage de bureau du Dell. Après le premier accord écran, choisir **Autoriser la mise à jour du mot de passe Remmina** pour le Dell.
2. **Sur le poste à étendre (Dell)**, choisir **Envoyer le mot de passe RDP à chaque connexion** pour l’Acer et confirmer sous 15 secondes. N’accorder cet accès qu’à un ordinateur personnel de confiance. Il pourra se connecter au bureau partagé.
3. Cliquer sur **Acer → Étendre l’écran**. Le compagnon utilise le mot de passe actuel du partage de bureau GNOME, y compris après un redémarrage. Le transfert passe par le canal SSH du réseau local avant l’ouverture de Remmina. L’extension ne change ni le mot de passe GNOME ni le pare-feu. Si l’identifiant a changé, modifier celui du profil Remmina. En cas de changement de profil SSH, arrêter puis réautoriser l’envoi après vérification.

Le mode automatique nécessite libsecret sur les deux postes, les deux trousseaux déverrouillés et la session graphique active sur l’Acer. Le bouton **Arrêter l’envoi** désactive les prochains transferts. **Bloquer la mise à jour** interdit l’écriture sur l’Acer. Pour retirer un accès déjà transmis, fermer la connexion, révoquer le droit écran et renouveler le mot de passe du partage sur le Dell. Le profil distant garde la dernière valeur reçue.

### Connexion depuis Activités

Sur le poste écran, laisser la session déverrouillée. Lorsque la fenêtre Remmina est identifiée, GNOME quitte Activités et affiche la connexion en plein écran. Le suivi dure au maximum 15 secondes. En cas de demande de certificat ou de mot de passe, la traiter dans Remmina. Une fenêtre ambiguë doit être sélectionnée manuellement.

Le survol du catalogue laisse la liste immobile. Utiliser la molette, le pavé tactile, la barre de défilement ou les touches de navigation.

## Reprise multi-postes

Installer le même RPM sur chaque ordinateur, puis rouvrir GNOME. **Ordinateurs → Options → Reprendre les sessions au démarrage** est actif par défaut. Le désactiver suspend les reprises d’applications et d’écrans sans fermer les fenêtres. Les deux sessions doivent être ouvertes et déverrouillées. L’ordre de connexion est libre.

1. Sur le poste qui affiche les applications, lancer une première fois chaque programme depuis Ordinateurs. Après trois secondes de vie du lanceur, vérifier **Options → Reprise des applications Waypipe**. Chaque couple ordinateur et application garde son profil et son dernier mode, y compris la compatibilité accrue et la variante avec capture. **Oublier sans fermer** retire uniquement cette reprise. Un miroir de fenêtre, une demande de portail et un arrêt forcé de Steam ne sont jamais rejoués.
2. Sur le poste dont le bureau doit être étendu, utiliser **Étendre l’écran** pour chaque destinataire. Sur chaque destinataire, autoriser le poste et enregistrer un profil Remmina RDP unique pour son adresse. La reprise vérifie les accords et ne transmet aucun mot de passe. Une connexion lancée hors du menu ne permet pas d’identifier le poste. Une sortie virtuelle non identifiée empêche l’ajout automatique d’autres écrans.
3. Configurer les écrans puis choisir **Écrans → Retenir cette disposition** ou attendre environ 24 secondes sans changement après confirmation dans GNOME. Le profil clavier et souris déjà choisi attend la fin de l’extension d’écran. Garder le même profil ou le modifier sous **Options → Clavier et souris au démarrage**.
4. Pour la recette, démarrer trois postes sur cinq. Vérifier la liste des applications, le nombre d’écrans et leur disposition. Démarrer ensuite les autres dans l’ordre inverse. Vérifier une seule ouverture par application et par poste. Refaire l’essai en redémarrant uniquement la source puis uniquement la cible.

Le compagnon réessaie les erreurs temporaires avec un délai croissant. Une identité modifiée exige une nouvelle vérification manuelle. Pour arrêter durablement une reprise, choisir **Oublier la reprise de cet écran** ou **Oublier sans fermer**. Fermer normalement l’application ou Remmina quand les deux postes restent disponibles retire également la reprise après vérification. En cas de rupture simultanée, une fermeture peut être interprétée comme une interruption. Si Remmina ne crée aucune sortie après une demande acceptée, vérifier son profil et relancer manuellement pour éviter des ouvertures répétées.

Cette fonction relance les programmes. Les documents, le point de sauvegarde du jeu et les fenêtres internes de chaque application dépendent du programme. Les essais temporaires de désactivation de la dalle restent temporaires.

### Redémarrage du seul poste distant

Avec les deux postes en 0.12.39, laisser la session du Dell ouverte. Vérifier séparément ces deux parcours.

1. Pour l’écran, vérifier que **Oublier la reprise de cet écran** mentionne l’Acer. Ne pas cliquer sur cette commande. Si elle manque, choisir une fois **Ordinateurs → Acer → Étendre l’écran** et attendre l’apparition de l’écran. Une disposition antérieure ne suffit pas pour demander une reconnexion. Sur l’Acer, conserver un seul profil Remmina enregistré, l’accord du Dell et la reprise activée.
2. Redémarrer l’Acer sans fermer Remmina au préalable. Ouvrir puis déverrouiller GNOME sur l’Acer. Le Dell doit retrouver une seule sortie et lui appliquer la disposition mémorisée. Une tentative peut être décalée jusqu’à une minute après un échec réseau, en plus du temps de connexion. Pour vérifier une fermeture volontaire, fermer Remmina en laissant les deux sessions disponibles. L’oubli exige deux réponses de l’ancienne session, la première après 12 secondes et la suivante au moins 30 secondes plus tard.
3. Pour les entrées seules, sans écran étendu, vérifier le profil émetteur sélectionné sur le Dell puis franchir le bord. Relancer uniquement l’Acer. Après déverrouillage, attendre **Tester le passage**, puis vérifier **Passage détecté**. Le bureau étendu suspend le partage indépendant des entrées pendant son utilisation.

### Codex sur un bureau à échelles différentes

Le changement de résolution de la dalle peut modifier le facteur XWayland du bureau entier. Si ChatGPT est déjà ouvert, Ordinateurs tente de préserver son cadre sur le même moniteur principal. La taille logique est corrigée seulement si les deux dimensions suivent exactement la variation inverse d’échelle, à trois pixels physiques près. Le module respecte les changements de bureau, le déplacement manuel et les fenêtres maximisées. Il ne peut pas changer le moteur graphique d’une application en cours.

Pour contourner la mise à l’échelle XWayland sur ce client, sauvegarder le travail, quitter toutes les fenêtres de ChatGPT puis ouvrir **Codex (Wayland)** dans la grille GNOME. Le lanceur fourni utilise le client local et son profil habituel. Une instance existante peut capter la demande et conserver son moteur initial. Pour revenir au choix de l’application, la quitter et utiliser le lanceur ChatGPT d’origine. La commande fit-codex déplace volontairement une fenêtre X11 vers la sortie virtuelle. Elle ne sert pas à stabiliser le moniteur principal.

### Fermer un écran virtuel

Sur le poste qui étend son bureau, **Ordinateurs** repère les fenêtres de chaque sortie virtuelle avant son retrait. Après déconnexion de Remmina, ouvrir **Activités**. Les fenêtres de la sortie disparue sont regroupées à la fin des bureaux sans quitter le bureau courant. Chaque écran retiré qui contenait des fenêtres normales obtient son propre bureau. Les dialogues suivent leur fenêtre parente. Les fenêtres épinglées à tous les bureaux conservent leur choix. Aucun bureau supplémentaire n’est demandé pour une sortie vide ou un miroir.

Avec les bureaux dynamiques, GNOME maintient aussi son dernier bureau vide et peut renuméroter les autres. En mode fixe, le nouveau bureau reste après fermeture des applications. Avec O-Tiling 2.13.00 version 32, Ordinateurs actualise les correspondances entre sorties et tuiles au changement d’écran. Si cette intégration est indisponible, une vérification différée reste prévue après retrait. Le [correctif Mutter](../packaging/README.md#mutter-512-sur-fedora-45) traite séparément les assertions sur les zones de travail.

Avec Dash to Panel 74, une nouvelle sortie virtuelle identifiable sans position enregistrée reprend le haut du moniteur principal physique. Une préférence par écran est prioritaire. Au retrait ou à la désactivation, Ordinateurs retire la valeur temporaire si elle est encore en haut. Après une interruption brutale du Shell, cette valeur peut rester enregistrée dans Dash to Panel.

Pour vérifier la correction, garder une fenêtre sur chacun de deux bureaux locaux, retirer un écran virtuel vide puis le reconnecter avec deux fenêtres. Vérifier après retrait les deux bureaux initiaux, le regroupement des deux fenêtres et la surface offerte à une nouvelle fenêtre sur le bureau vide. Un écran qui revient ne rappelle pas automatiquement les fenêtres rangées.

### Retrouver la disposition

Le poste conserve jusqu’à 32 configurations de sorties actives. Une correspondance exacte a priorité. Si un écran manque, une disposition plus complète peut être adaptée aux écrans présents. Un trou laissé par une sortie intermédiaire entraîne un rangement horizontal dans l’ordre enregistré. Le changement est temporaire et vérifié par Mutter avec les modes disponibles, les échelles, les rotations et le principal. Une sortie inconnue, un mode incompatible ou un miroir empêche cette restauration. **Oublier la disposition** efface les dispositions locales et suspend leur apprentissage.

### Jouer sur le câble Ethernet

En mode **Normal · Waypipe**, ouvrir **Ordinateurs → Options** sur le Dell. Le plafond de jeu passe de 60 à 90 puis à 120 i/s et revient à 60 au clic suivant. Commencer à 60 sur un écran à 60 Hz. Quitter entièrement Steam sur l’Acer avant de le relancer depuis le Dell. Les processus existants conservent leur environnement.

Dans **Options → Gérer les ordinateurs → Tester Waypipe**, vérifier la vidéo et MangoHud du pair. Pour les jeux OpenGL natifs, installer au besoin MangoHud sur l’Acer avec `sudo dnf install mangohud`. Certaines applications exigent des bibliothèques 32 bits, une option de lancement spécifique ou leur propre limiteur. Le plafond est demandé au moteur de rendu, sa prise en charge doit être vérifiée en jeu. Le profil vise Steam, les raccourcis Steam numériques et Borderlands. Il ne règle pas le débit de Moonlight ou de Remmina.

Sur le Dell, choisir **Acer → Mesurer le débit · 2 s** pendant la même scène de jeu pour chaque essai. Ou lancer une série avant de reprendre la partie.

```sh
mkdir -p build
for i in {1..6}; do
  distributed-desktops link-stats acer --seconds 5
done | tee build/debit-jeu.log
journalctl --user -b -u distributed-desktops.service --no-pager | grep 'Waypipe game'
```

Comparer le repos puis la même scène dans les deux modes avec H.264 demandé, en relançant Steam entre essais. Les flèches indiquent le débit moyen reçu et envoyé sur toute l’interface. Le pourcentage retient la direction la plus chargée de l’intervalle. Le journal indique les réglages demandés. Il ne mesure pas les FPS ni l’utilisation réelle de l’encodeur. Si le débit diminue sans amélioration des saccades, comparer les temps de rendu, la charge des deux GPU et l’effet du bureau RDP ouvert ou fermé.

### Étendre en un clic

Dans la session graphique de l’Acer, après installation, enregistrer l’autorisation préalable pour le Dell déjà associé. Exécuter sans sudo.

```sh
distributed-desktops display-access dell allow
distributed-desktops display-access dell show
```

Les valeurs attendues sont `automatic: true`, `share: true` et `remmina_profile: saved`. Le programme retrouve l’adresse privée dans la clé de contrôle gérée. En cas de SOURCE_UNAVAILABLE, vérifier l’adresse du câble directement sur le Dell, puis employer par exemple `distributed-desktops display-access dell allow --address 10.23.45.10` si elle correspond. Si le partage est désactivé, activer le partage de la liste des bureaux dans les réglages d’Ordinateurs. Pour retirer l’accord, choisir Écrans sur l’Acer ou exécuter `distributed-desktops display-access dell deny`.

Avec `quick_connect`, enregistrer un profil Remmina RDP vers cette adresse. Vérifier le certificat et utiliser le trousseau local pour les identifiants. Avec `ambiguous_or_invalid`, vérifier les doublons et l’adresse. Ces vérifications sont indépendantes de l’autorisation de l’extension.

1. Sur le Dell, configurer une fois le **Partage du bureau** GNOME sur le réseau de confiance. Sur l’Acer, conserver un seul profil Remmina RDP pointant vers l’adresse privée du Dell. Tester sa connexion et vérifier le certificat puis fermer cette vue. Le bureau de l’Acer doit être déverrouillé et partagé avec le Dell par Ordinateurs.
2. Dans le panneau du Dell, sélectionner **Acer → Étendre l’écran**. Le mode étendu est choisi automatiquement. Si le partage est inactif, la page de configuration s’ouvre. Après activation, sélectionner à nouveau le bouton.
3. Sans accord préalable, sur l’Acer, dans les deux minutes, ouvrir **Ordinateurs** puis vérifier le nom et l’adresse du Dell. **Autoriser et connecter** ouvre Remmina en plein écran et mémorise l’accord pour ce pair et cette adresse. **Refuser** ne modifie rien. Sans profil, Remmina propose une connexion directe sur le port standard. L’authentification et les certificats restent gérés par Remmina.
4. Les fois suivantes, cliquer sur **Acer → Étendre l’écran** depuis le Dell. Vérifier que le nouvel écran apparaît dans **Écrans**. Fermer Remmina sur l’Acer pour déconnecter. Pour retirer le droit des prochaines ouvertures, choisir **Écrans → Révoquer l’accès écran** sur l’Acer.

Le bouton nécessite un profil LAN avec lecture des bureaux. Lorsqu’un écran virtuel est déjà détecté, passer par **Écrans**. Ne pas ouvrir de capture dans l’autre sens simultanément.

### Contrôler les bureaux de l’Acer

1. Ouvrir **Ordinateurs → Acer**. Le mode hybride est actif par défaut.
2. Choisir **Bureaux** pour voir la liste actualisée et la mention **actif**. Les applications, le partage des périphériques et les actions d’affichage se trouvent dans le même menu selon les droits du profil.
3. Sélectionner un autre bureau pour voir la confirmation. Une bascule peut masquer Remmina. Si la flèche ↩ apparaît, utiliser **Acer → Bureaux → Revenir au bureau précédent**.

Ce mode lit les cartes des profils LAN autorisés. Il ne lance pas de capture,
ne change pas de bureau à la connexion et n’exige pas Waypipe. Les applications
déjà ouvertes sur l’Acer restent sur l’Acer. Les fenêtres Waypipe peuvent être
associées séparément dans **Fenêtres Waypipe**.

**Si l’accès est indisponible**, le message sous le nom du poste indique la
cause observée. Déverrouiller la session de l’Acer si nécessaire. La reprise
automatique des lectures attend progressivement jusqu’à 30 secondes entre
tentatives et se suspend après cinq minutes. Rouvrir le menu ou sélectionner
**Options → Actualiser** pour relancer la lecture. Une empreinte modifiée ou une clé refusée
exige une vérification sur l’hôte. Ne pas supprimer les clés.
Les commandes suivantes concernent une première installation ou une mise à
jour des deux machines pour les invitations et Waypipe.

## Transition entre le partage des entrées et RDP

Après installation de la 0.12.39 et réouverture de la session, enregistrer le travail en cours pour le premier essai. Sur le Dell, utiliser **Ordinateurs → Acer → Étendre l’écran**. Le menu suspend le partage clavier et souris, attend la fin de son processus, puis demande à l’Acer de connecter Remmina. Si cet arrêt n’est pas confirmé sous huit secondes, la demande est annulée. Un incident passé dans le journal ne bloque plus la connexion.

Le partage indépendant reste suspendu pendant la connexion et tant que l’écran virtuel existe. Après déconnexion, attendre deux secondes de stabilité. Seul un profil autorisé toujours sélectionné avec la même identité et la même direction peut reprendre. Le menu permet d’annuler la reprise. Un partage manuel sans profil de démarrage doit être relancé manuellement.

Pour le premier essai, vérifier dans Écrans l’apparition de la nouvelle sortie puis fermer Remmina et vérifier le retour du partage. Une connexion lancée directement depuis Remmina ne passe pas par la préparation du menu. Dans ce cas, arrêter d’abord le partage clavier et souris sur le Dell.

## Utiliser Activités et l’écran de l’Acer

Activer **Options → Cartes dans Activités**, puis appuyer sur **Super**. Laisser cette dernière option désactivée pour limiter les interactions avec les extensions qui réorganisent la vue. Les cartes à droite représentent les bureaux distants autorisés avec leur nom et leur nombre de fenêtres. Elles ouvrent une confirmation après relecture. Elles ne transfèrent ni les fenêtres existantes ni des images en direct. Le mode lecture seule laisse les cartes visibles.

### Depuis le menu Ordinateurs en haut à droite

1. **Dell** — Ouvrir **Écrans**. Le schéma indique les écrans réellement actifs. Une étoile repère le principal. En l’absence d’écran virtuel, choisir **Utiliser un écran supplémentaire** si le mode miroir est actif. Si le partage est désactivé, utiliser **Configurer le partage du bureau…** et activer **Partage du bureau** sur un réseau de confiance. Vérifier l’adresse, le port et les identifiants de partage du Dell. Le compte SSH n’est pas nécessairement celui du partage.
2. **Acer** — Ouvrir Remmina en plein écran et connecter le profil RDP vers le **Dell**. L’adresse suggérée dans le menu du Dell correspond au câble lorsque le profil utilise cette interface et qu’elle possède une seule IPv4 privée. Vérifier l’identité du serveur avant d’accepter un certificat. Reconnecter après un changement de mode. Une connexion du Dell vers l’Acer ouvre la session opposée. Éviter deux captures réciproques.
3. **Dell** — Ouvrir **Écrans**. Le rectangle vert repère un écran virtuel possible. Vérifier son apparition après connexion, car le nom Meta ne garantit pas l’identité du client. Choisir gauche, droite, dessus ou dessous. Confirmer dans GNOME après avoir contrôlé le passage du pointeur. Pour un décalage précis, un miroir ou plusieurs sorties virtuelles, choisir **Positionner les écrans…**. Conserver les trois écrans à 100 % pour la recette.
4. Activer Calculatrice, rouvrir **Écrans** puis choisir **Déplacer** vers la sortie voulue. Le raccourci concerne une fenêtre ordinaire déplaçable. Une fenêtre déjà ouverte dans la session de l’Acer reste dans cette session. Une bascule de bureau Acer peut masquer Remmina.

Le bouton de partage ouvre la page système GNOME. L’extension ne modifie ni le mot de passe du serveur GNOME ni le pare-feu. Elle n’active pas de service de partage sans intervention.

Références consultées le 28 décembre 2026 pour GNOME 51.2 — [réglage des écrans](https://help.gnome.org/gnome-help/display-dual-monitors.html), [interface Mutter](https://github.com/GNOME/mutter/blob/main/data/dbus-interfaces/org.gnome.Mutter.DisplayConfig.xml) et [vue Shell](https://github.com/GNOME/gnome-shell/blob/main/js/ui/layout.js).

## Ajouter un ordinateur et parcourir le catalogue

Pour un nouveau profil sur câble, choisir **Ajouter un ordinateur**. Entrer un alias, l’adresse privée et le compte du poste distant. Laisser le nom vide pour conserver l’alias. Sans interface saisie, le Dell cherche une route locale directe à l’enregistrement. Si la détection échoue, utiliser le nom de l’interface du Dell. Choisir ou créer la clé de contrôle et sélectionner les droits souhaités. Pour ajouter ensuite Waypipe, utiliser **Créer une invitation**.

Dans **Applications**, faire défiler la zone avec la molette ou le pavé tactile. Les contrôles **Page suivante** et **Page précédente** changent de lot de 100. **Catalogue uniquement** indique qu’aucun lancement n’est proposé. Vérifier les permissions avant de modifier les clés. Le détail des contrôles locaux se trouve dans **Diagnostic avancé**.

## Installer le même RPM sur les deux postes

Enregistrer la partie, fermer le jeu et quitter Steam avant la mise à jour. Depuis le Dell, utiliser le compte personnel pour le transfert. La clé de
contrôle du projet est limitée au compagnon et ne sert pas à copier le RPM.

```sh
rpmfile=distributed-desktops-0.12.39-1.um45.x86_64.rpm
(cd dist && sha256sum -c SHA256SUMS)
sha256sum "dist/$rpmfile"
timeout 90s scp -F /dev/null -o ConnectTimeout=8 -o ConnectionAttempts=1 \
  -o BindInterface=enp1s0 -o StrictHostKeyChecking=yes \
  -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive \
  "dist/$rpmfile" compte_distant@10.23.45.20:
make install-rpm && make check-rpm
```

Sur l’Acer, comparer le SHA256 complet avec le Dell avant l’installation
du RPM local non signé. En cas d’écart ou de clé SSH modifiée, arrêter.

```sh
cd ~
rpmfile=distributed-desktops-0.12.39-1.um45.x86_64.rpm
sha256sum "$rpmfile"
```

Après vérification sur l’Acer, exécuter les commandes suivantes.

```sh
sudo dnf --disablerepo='*' install "./$rpmfile"
distributed-desktops --version
```

Enregistrer le travail en cours et rouvrir les deux sessions GNOME. Sur chaque
machine ouvrir **Ordinateurs → Options → Gérer les ordinateurs** ou utiliser
`gnome-extensions prefs distributed-desktops@example.org`.

## Étendre l’accès existant à Waypipe

**Réserver cette option aux appareils personnels de confiance.** La clé Waypipe
permet de lancer des commandes avec les droits du compte distant et autorise
les transferts de ports. Les clés générées automatiquement sont sans phrase
secrète. Le contrôle des bureaux seul ne nécessite pas cet accès.

1. **Dell** — Dans la section `acer`, choisir **Créer une invitation**.
   Vérifier dans **Mon identité** l’adresse du câble, par exemple
   `10.23.45.10` sur `enp1s0`. Saisir cette adresse locale, activer
   **Inclure Waypipe et activer le lancement sortant** puis **Préparer les clés
   et l’invitation**. Cette étape ajoute le chemin de la seconde clé et la
   permission sortante au profil. Garder les deux empreintes affichées.
2. **Dell** — Choisir **Envoyer par la connexion déjà autorisée**. L’invitation
   publique reste disponible dix minutes. Un nouvel envoi remplace le précédent.
3. **Acer** — Ouvrir ou rouvrir **Invitations et accès entrants**. Sous
   **Invitation reçue · dell**, choisir **Examiner sans autoriser** ou **Refuser**.
   Si elle n’apparaît pas, vérifier les versions, le réseau et le compte.
   Le transfert manuel du texte public reste possible via **Copier l’invitation**
   puis **Importer une invitation** sur l’Acer avec l’alias existant `dell`.
4. **Acer** — Relever directement sur l’écran du Dell son adresse et ses deux
   empreintes complètes, puis les saisir. Contrôler les permissions, lire
   l’avertissement d’accès shell et ne cocher l’accord que si cet accès est
   souhaité. Cliquer sur **Accepter et installer les clés publiques**.
   Ne jamais transmettre une clé privée. Les droits du profil existant sont
   conservés. Les options de partage de bureaux dans **Réglages** restent séparées.
5. **Dell** — Choisir **Tester Waypipe**. Le test examine les deux connexions SSH,
   les permissions et les exécutables. Il ne crée ni fenêtre ni tunnel graphique.
   Si la demande a été refusée ou abandonnée, désactiver **Lancer des applications**
   dans le profil Dell pour revenir aux seuls droits déjà accordés.

## Premier lancement et bureaux hybrides

Depuis le Dell, ouvrir **Ordinateurs → Acer → Applications**, sélectionner
Calculatrice, vérifier le profil graphique et la route LAN, puis confirmer
**Normal · Waypipe**. Vérifier visuellement l’apparition de la fenêtre.
**Demande envoyée** ou `START_REQUESTED` ne garantissent pas son affichage.
Une coupure peut fermer une application Waypipe et perdre le travail non enregistré.
La recherche GNOME accepte aussi `calculatrice acer` après chargement du catalogue.
Sélectionner un résultat d’application dans la recherche lance directement
l’application avec le profil automatique.

Sous **Acer → Fenêtres Waypipe**, sélectionner **Associer une fenêtre**, choisir
la fenêtre affichée localement et confirmer. L’association est manuelle.
L’extension ne garantit pas l’origine d’une fenêtre à partir de son titre.
La fenêtre associée peut être rappelée, déplacée vers un bureau ou un écran
local, ou dissociée sans fermeture. Le processus reste sur l’Acer. Rien n’est
capturé. Les associations sont temporaires et disparaissent avec l’extension.

Les entrées du catalogue sont sélectionnables avec le droit de lancement. Les lanceurs graphiques sont relus sur l’Acer à chaque demande. Les entrées en terminal, les commandes shell explicites et les formats non pris en charge sont refusés. Les applications à instance unique ou confinées peuvent ne pas ouvrir de nouvelle fenêtre. Xwayland Satellite est utilisé si négocié pour les applications génériques et reste requis pour Steam. Pour Steam, fermer toute autre instance sur l’Acer.
Le son, les manettes, les performances GPU et les sessions de jeu restent à vérifier.

La recherche `bureaux acer` ouvre le menu de contrôle. Les cartes récemment
consultées restent recherchables une minute. Leur sélection relit la liste
et demande confirmation avant tout changement. Après une bascule du menu,
la flèche ↩ signale le retour disponible sous le poste concerné. Les bureaux
distants ne diffusent aucune image. Voir [les précautions Remmina](BASCULE.md).

## Vérifications facultatives dans le terminal du Dell

```sh
unset DD_SIMULATE
mkdir -p build
distributed-desktops check-host acer --connect | tee build/controle-060.json
distributed-desktops waypipe-check acer | tee build/waypipe-0100.json
make check-ui && make check-session
```

Conserver les informations d’identité, profils, invitations et empreintes hors
des rapports publiés. Si l’authentification échoue avec une clé protégée,
vérifier sa disponibilité dans l’agent SSH du compte local.

## Retirer une autorisation

Sur l’Acer, **Invitations et accès entrants → dell** permet de désactiver le
lancement puis d’enregistrer pour retirer uniquement l’entrée Waypipe gérée.
La révocation complète demande une confirmation et retire aussi le contrôle
géré. Vérifier les lignes modifiées manuellement dans `~/.ssh/authorized_keys`.
Fermer séparément les sessions déjà ouvertes après enregistrement du travail.
Sur le Dell, ajuster ensuite les autorisations demandées. Le retrait des droits
ne supprime pas les fichiers de clés privées.

## Premier appairage entre deux autres postes

Créer un profil LAN avec le compte et l’IPv4 du serveur, l’interface locale
du client et **Créer ou réutiliser une clé de contrôle dédiée**. Demander
d’abord le catalogue et la liste des bureaux. Pour un serveur encore inconnu,
utiliser **Réglages → Clé du serveur SSH**. Copier la clé publique du serveur
vers le client et comparer séparément l’empreinte affichée sur le serveur.
L’enregistrement refuse les conflits. Transférer ensuite le texte public de
l’invitation manuellement par un canal de confiance. L’envoi SSH intégré exige
déjà un accès de lecture sur le câble. Le serveur choisit l’alias et les droits.
