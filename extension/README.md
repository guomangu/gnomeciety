# Ordinateurs · GNOME Shell 51

Le clic sur le partage ouvre une fenêtre de placement hors du menu. Les profils sont affichés dans une section des options. Ne pas imbriquer deux PopupSubMenuMenuItem, car le second peut fermer le premier sous GNOME 51.

La session de saisie reste active en ouvrant les applications, en changeant de fenêtre ou de bureau et pendant les changements de zones physiques gérés par Lan Mouse. La transition RDP la suspend. Le verrouillage et la désactivation la ferment. La case de la fenêtre de placement enregistre le démarrage après confirmation du moteur. Dans Options, `inputShare.js` propose aussi les directions déjà autorisées et revérifiées par le compagnon. Une sélection explicite est requise. Le lancement automatique est explicite par profil, reporté au démarrage de la session et annulable. Sur RECONNECT, le menu quitte l’état prêt et conserve le même processus de supervision. Le menu indique si le compagnon attend le réseau, GNOME ou le déverrouillage distant. Un verrouillage local conserve le profil automatique encore en attente avant le portail ou suspendu pour une transition d’écran. Une occupation locale avant le portail retarde le nouvel essai de l’émetteur sélectionné de 2 à 60 secondes. Une occupation explicite du récepteur termine la tentative. [Guide](../docs/PARTAGE_ENTREES.md#enregistrer-et-démarrer-automatiquement).

`inputShare.js` gère la réception à la demande via RequestInput ou une émission par bord sur le LAN. Le menu conserve un tube de vie vers le compagnon. Seuls les identifiants de pairs et les états du partage remontent au menu. [Parcours de vérification](../docs/PARTAGE_ENTREES.md).

`extension.js` présente les hôtes, leurs applications et leurs bureaux. Les appels passent par le bus de session. Les profils graphiques et la source choisie dans `prefs.js` s’appliquent à toutes les cibles et restent soumis à la politique du compagnon. En simulation, saisir `isolated`. Sur matériel, vérifier la source et sa correspondance avec `validated_source` avant utilisation. Voir · Remmina utilise le mode remmina-target. Une fiche ouverte ne réserve aucune vue. La connexion automatique requiert une source concordante et une seule fiche. Fermer la connexion dans Remmina. Avec les droits de diffusion et de lancement, le catalogue permet de demander une fenêtre déjà ouverte dans les deux modes. Le pont HasWindow renvoie un booléen pour un identifiant desktop exact, uniquement quand la session active autorise le partage de la liste des bureaux.

`bridge.js` exporte sur org.gnome.Shell le pont Bridge1 pour la session utilisateur déverrouillée. Le partage et le changement de bureau nécessitent chacun un accord local. Les applications du même utilisateur sur le bus peuvent appeler ce pont. L’index ne sert qu’à nommer le bureau. La session, la révision et les identifiants changent pour empêcher une activation périmée.

Vérifier chaque module avec `node --check`, puis compiler [les réglages](schemas/README.md) et [les traductions](po/README.md) dans la copie destinée au paquet. En session GNOME 51 de test, vérifier le clavier, les refus par défaut, la suppression d’un bureau, le verrouillage et vingt cycles de désactivation.

Dans le menu, ouvrir **Gérer les ordinateurs**. La première page appelle
`profiles` et présente les profils locaux. Utiliser **Ajouter un ordinateur**
ou choisir son nom pour modifier la configuration avec `save-host`. Saisir
le compte SSH seul, sans adresse ni signe @. L’interface réseau est
celle du poste depuis lequel on se connecte. Le champ de contrôle attend
le chemin local de la clé privée, par exemple `~/.ssh/controle`. Le
formulaire développe `~/` vers le dossier personnel. Ne jamais coller
le contenu de la clé. La clé Waypipe peut rester vide pour consulter
les applications et changer de bureau. Seule l’autorisation **Lancer
des applications** impose une deuxième clé privée distincte. La création d’une clé dédiée nécessite une action explicite. Dans chaque groupe, la vérification locale examine les
prérequis sans connexion distante. Seul le bouton de test SSH appelle
`check-host --connect`. Après l’enregistrement, rouvrir le menu pour
actualiser la liste.

`machines.js` contient les formulaires et appels asynchrones à la CLI.
`prefs.js` conserve les réglages de partage, de source et de GPU sur la
seconde page. Dans une session graphique de test, `make check-ui` ouvre
les préférences empaquetées avec une configuration temporaire.

Le pont GNOME 51 exige une session utilisateur active et déverrouillée.
Il consulte le proxy logind interne de ScreenShield. Si ce proxy manque
ou que la session n’est pas active, il renvoie `SESSION_LOCKED`. Vérifier
cette API interne à chaque mise à jour de Shell. `DENIED` indique un
refus de permission. `STALE_WORKSPACE` impose de relire la liste après
un ajout, retrait, réordonnancement ou changement de bureau actif.
La désactivation libère les signaux et l’objet D-Bus même après une erreur
de démarrage.

Le menu s’appuie sur les droits sortants. Si seule la lecture des bureaux
est accordée, les bureaux sont affichés sans commande d’activation.
Sélectionner un bureau inactif ouvre la confirmation locale avec un
avertissement sur Remmina. **Annuler** recharge la liste sans changer
de bureau. Après confirmation, la réponse est vérifiée par une nouvelle
lecture de la même session. Une réponse manquante entraîne une demande
de statut, sans deuxième activation. L’hôte conserve son propre contrôle
de permission et de verrouillage.

Après une activation vérifiée, rouvrir **Bureaux** sur le même hôte et
choisir **Revenir au bureau précédent**. Le menu mémorise uniquement
en mémoire vive les identités des deux bureaux et de la session. Le retour
demande un nouvel accord et une relecture des droits et des bureaux.
Il disparaît si le bureau initial a été supprimé, si un autre bureau
est actif ou si la session, les droits nécessaires ou le compagnon
ne correspondent plus. Il ne s’agit pas d’un historique persistant.
Tester ces cas hors écran avec
`python3 -B -m unittest discover -s tests -p test_menu.py` depuis la racine.

**Commande locale** donne la version de la CLI trouvée par les préférences
dans leur propre PATH. Les versions sans option `--version` apparaissent
comme anciennes. Une commande absente ou une sortie invalide est signalée
séparément. **Actualiser** répète cette lecture locale. Seul le diagnostic SSH
affiche la version du compagnon distant lorsqu’il la communique.

**Mon identité** affiche en haut des préférences les informations locales
utiles à l’autre poste. Chaque bouton copie uniquement la valeur choisie.
L’identifiant du profil est un alias libre sur le poste qui se connecte.
Le compte SSH correspond au compte local affiché ici. Communiquer les
informations par un canal de confiance et comparer l’empreinte du serveur
avant l’appairage. Copier une valeur ne donne aucun droit d’accès.

## Invitations

`pairing.js` s’ouvre depuis **Créer une invitation** pour un profil
sortant et **Invitations et accès entrants** sur la machine qui reçoit.
Sur un profil existant, garder la clé de contrôle et réutiliser le même
alias de pair à la réception. L’option Waypipe crée ou réutilise une
deuxième identité et active le lancement sortant. Elle permet au détenteur
de la clé d’exécuter des commandes avec tous les droits du compte distant.
Réserver ce mode aux deux postes personnels de confiance.

Copier uniquement le texte public de l’invitation. Vérifier séparément
l’IPv4 privée source et les empreintes par un canal indépendant avant
d’accepter. L’identité du serveur SSH doit aussi être vérifiée séparément.
Modifier ensuite les droits dans la section du pair. La révocation vise
les nouvelles connexions et laisse les sessions déjà ouvertes intactes.

Sur un LAN déjà appairé, envoyer l’invitation depuis le profil. Rouvrir
les accès entrants pour voir la demande et la refuser ou l’examiner.
`trust.js` gère l’empreinte du serveur pour les nouveaux profils.

`hybrid.js` associe en mémoire les objets fenêtre choisis par l’utilisateur.
Le menu vérifie leur présence et celle du bureau avant déplacement. La
recherche de bureau déclenche une relecture et une confirmation. La
flèche ↩ indique qu’un retour est disponible dans **Bureaux** sous le poste concerné.
Voir le [parcours GNOME](../docs/ASSISTANT.md).

Pour une invitation, seule l’IPv4 privée de l’interface du profil est
proposée. Si cette interface a plusieurs adresses ou si elle est absente,
renseigner la source explicitement. Le préremplissage ne modifie aucun
droit. Après un redémarrage, le mode hybride reprend les lectures. **Tester la connexion SSH** complète le diagnostic.
Si le contrôle fonctionne mais que Waypipe manque, les bureaux conservent
leurs autorisations. Utiliser **Tester Waypipe** pour isoler le lancement.

## Import automatique

Le commutateur du panneau mémorise le choix dans GSettings. `WorkspaceImports`
dans `hybrid.js` lit uniquement les profils LAN ayant le droit de liste.
Une seule lecture par poste est en vol. Le menu ouvert réactualise les cartes
toutes les 15 secondes. Les échecs transitoires utilisent des délais de 1 à 30
secondes pendant cinq minutes. Une perte de service invalide les cartes.
Les actions de navigation sont différées jusqu’à la fin de l’événement GNOME
et annulées si le bouton est détruit entre-temps.

En cas de lancement refusé, ouvrir **Tester la connexion SSH**, puis
**Tester Waypipe**. Le premier contrôle distingue le droit de lancement
sur le pair des droits de lecture. Le second teste l’identité interactive
et les applications détectées sans lancer de fenêtre. Une invitation
Waypipe autorise un accès shell complet au compte de l’hôte. Ne l’accepter
que si cet accès est voulu.

`screens.js` propose les choix de bureaux de Mutter et les corrections V-Shell au clic, avec relecture de la valeur et contrôle des clés verrouillées. `corner.js` annule le délai en cas de transition native. `bridge.js` compte les fenêtres propres au bureau. Comparer aux affectations Meta avec `bash tests/overview-lab.sh --repair`.

`activities.js` réserve les cartes LAN au sélecteur de fenêtres. La grille, la recherche et les transitions masquent le conteneur réactif. Tester les points de pagination via `bash tests/grid-lab.sh --vshell` depuis la racine. Vérifier le focus, le défilement et la fermeture avant confirmation. `displays.js` lit la disposition Mutter à l’ouverture de la page et à chaque changement de moniteur. GNOME conserve le placement et sa confirmation. `errors.js` partage les explications entre le panneau, les préférences et la recherche.

`ScrollSection` borne la hauteur des listes chargées après ouverture et suit le focus des lignes. Tester la molette et les deux sens de pagination selon [la recette UX](../docs/AUDIT_UX.md). Dans `machines.js`, les profils occupent l’accueil. Identité et version disposent de leur page et les données de transport sont sous Diagnostic avancé.

Le redimensionnement de ScrollSection suit `notify::mapped` de Clutter. Le signal GTK `map` reste réservé aux pages de préférences.

Le panneau s’appuie sur `screens.js` pour les actions Écrans, sur `topology.js` pour décoder la disposition commune aux deux interfaces et sur `placement.js` pour calculer les quatre côtés. La vérification puis la demande persistante utilisent le même numéro de configuration. En cas d’ambiguïté, utiliser le panneau natif. Voir le [contrat DisplayConfig de Mutter](https://github.com/GNOME/mutter/blob/main/data/dbus-interfaces/org.gnome.Mutter.DisplayConfig.xml) consulté le 28 décembre 2026 et les tests sur variants.

`displayLink.js` place **Étendre l’écran** dans chaque menu de poste admissible et gère le premier accord de deux minutes et sa révocation dans Écrans. Le pont vérifie le partage et le verrouillage. Les cartes de la vue Activités sont créées seulement si les deux options sont actives. Vérifier le nettoyage en désactivant les cartes tout en gardant le menu hybride actif.

`performance.js` ajoute la cadence et le commutateur vidéo au sous-menu Options. La mesure de deux secondes est asynchrone et annulée avec le Shell. Le menu Écrans suit les modifications de l’autorisation locale, y compris celles de la CLI.

`displayResume.js` sonde jusqu’à trois postes en parallèle, sérialise les demandes et attend une nouvelle sortie unique. Après disparition, il attend douze secondes puis exige deux réponses de la même ancienne session espacées d’au moins trente secondes pour oublier la liaison. Une erreur temporaire invalide la confirmation. Une nouvelle session peut être reconnectée dès la première sonde réussie. Les sondes du clavier et de l’écran partagent la lecture de la topologie lorsque celle-ci est inconnue. `layoutMemory.js` compare les géométries avant restauration par `screens.js`. `displayLink.js` présente les accords séparés d’envoi et de réception. Aucun mot de passe ne passe par le Shell. Pour la navigation du catalogue, tester `ScrollSection` à la molette, au pavé tactile et au clavier selon [la recette](../docs/AUDIT_UX.md).

Dans `ScrollSection`, seul le clavier révèle automatiquement la ligne active. Le focus peut aussi provenir du survol. `displayLink.js` confie le premier affichage à `fullscreen.js` pendant 15 secondes au plus, puis libère le suivi. L’activation GNOME ferme Activités et la demande de plein écran reste ponctuelle.

`chatWindowScale.js` observe les seuls changements de moniteurs. Pour le client ChatGPT du Dell, il compare les cadres logiques après stabilisation, vérifie l’identité du principal et demande un rafraîchissement. Si Blur my Shell 81 gère déjà cette fenêtre, son propre calcul de géométrie est sollicité. Aucun changement permanent de ses préférences. Contrôler le délai et les annulations avec test_codex_display.py.

Au retrait d’une sortie virtuelle, `retiredDisplay.js` suit les fenêtres par connecteur avant la réaffectation de Mutter. `parkWindows.js` les regroupe sur un bureau dédié sans l’activer. Vérifier qu’une sortie vide ne crée aucun bureau et que les autres fenêtres gardent leur bureau, y compris après les migrations différées du gestionnaire de tuiles.

Avec [O-Tiling](https://github.com/oliwebd/o-tiling) 32 (2.13.00), `tilingTopology.js` accède au module actif. Il met à jour le cache des écrans et les références de moniteurs dans les arbres par connecteur. Une migration encore programmée pour cette disposition est annulée avant réaffectation. Aucune méthode remplacée. Tester toute mise à jour tierce sur le [banc privé](../tests/rdp/README.md) avant d’étendre cette compatibilité. En cas de contrat inconnu, `tilingGuard.js` conserve la correction tardive de repli. Avec cache synchronisé, il veille seulement à la minimisation.

`virtualPanel.js` utilise l’ordre DisplayConfig de [Dash to Panel](https://github.com/home-sweet-gnome/dash-to-panel/blob/master/src/panelSettings.js) 74 et son objet SETTINGS actif. Sur changement de configuration, ajouter uniquement les entrées TOP manquantes des sorties Meta identifiables, lorsque le principal physique est en haut. Préserver les choix explicites, le réglage global et les changements de position effectués pendant la connexion. Aucune scrutation. Vérifier deux connexions avec DD_LAB_PANEL=1.

`tiling.js` surveille l’état de l’extension O-Tiling dans GNOME Shell. Le suivi de taille est suspendu dès son activation, y compris pendant les transitions. Aucune préférence tierce n’est modifiée. En son absence, `importedWindows.js` observe les fenêtres Waypipe reconnues par le compagnon ou confirmées manuellement. `windowFit.js` adapte le cadre aux coordonnées logiques de Mutter. Valider les changements d’écran à la souris et au clavier selon [la recette](../docs/AUDIT_UX.md).

`corner.js` complète le coin actif par un survol temporisé sans barrière ni modification des réglages GNOME. Le raccourci respecte le plein écran et les menus. `bridge.js` publie la version du code chargé et l’état de délégation. Aligner `RUNTIME_VERSION` sur la version du compagnon lors de chaque publication. Le diagnostic est visible dans Mon identité.

Dans Écrans, les commandes manuelles ciblent la fenêtre active du moniteur virtuel et revérifient sa géométrie disponible. Annuler dans le catalogue invalide le choix. Le menu ne ferme ni ne relance Steam. Le menu distingue les paramètres prévus, la réception par le compagnon et la transmission à Waypipe. Tester Waypipe signale les processus associés au jeu sans en déduire leur rôle, ainsi que les débuts et fins de suivi par Steam.

Dans le catalogue, **Afficher le jeu** réactive une fenêtre identifiée localement par titre ou classe. Une fenêtre de jeu locale peut aussi correspondre. Aucune association automatique au pair. Dans Écrans, le centrage explicite à 80 % respecte la zone utile. Le raccourci flottant est lu sans modifier O-Tiling.

Tester Waypipe distingue le processus du jeu, son lanceur et les processus associés.

`screens.js` fournit les sorties Mutter à `windowRecovery.js`. **Écrans → Garder les fenêtres sur un seul écran** ajuste les fenêtres normales flottantes après ouverture, dépôt, changement de disposition ou retour de l’aperçu. Ne pas intervenir pendant le déplacement. Le contrôle exclut les écrans en miroir, les dialogues, les fenêtres maximisées, en plein écran et les tuiles détectées par Mutter. Les contraintes de taille minimale restent prioritaires. Vérifier le dépôt sur deux écrans physiques puis sur une sortie virtuelle, le redimensionnement et la désactivation du réglage avec les tests de récupération et [la recette](../docs/ASSISTANT.md#bureau-étendu-et-fenêtres-hors-écran).

`recoveryGeometry.js` choisit l’écran du transfert confirmé ou celui où la surface visible est la plus grande. Si la fenêtre est entièrement hors écran, le moniteur affecté par Mutter sert de secours. Les dimensions logiques sont bornées à la zone utile. Quand le tampon englobe le cadre, une marge par côté de 1 à 64 pixels logiques réserve les ombres du client. Les effets externes au tampon ne sont pas mesurables ainsi. Aucune découpe du contenu ni écoute continue des changements de taille.

Les deux contrôleurs de placement consultent `managesOwnFrame` dans `windowFit.js`. Les classes numériques Steam et les titres de rendu DirectX sont exclus pour éviter de contrarier les dimensions fixes des jeux. « Afficher le jeu » restaure et active la fenêtre directe sans garantir la capture du pointeur.

Le catalogue présente deux choix pour chaque application autorisée. **Normal · Waypipe** utilise la cible `current`. **Compatibilité accrue · plein écran isolé sans MangoHud** lance un bureau KWin à une seule sortie. Les deux modes demandent H.264 pour les images DMA-BUF compatibles. Vérifier la disponibilité de la vidéo sur les deux postes en cas de `VIDEO_UNAVAILABLE`. Pour une application ordinaire, le compagnon local doit annoncer `app.isolated` et `app.safe` pour la cible `app-isolated`. Une instance déjà ouverte peut reprendre la demande sur le poste distant. Fermer les instances après enregistrement. La capture est désactivée par défaut pour les applications ordinaires. Lorsque le compagnon annonce `app.pointer`, cocher **Capturer la souris en mode isolé** pour cette application et ses reprises, par exemple lors du lancement de Steam. La cible locale `app-isolated-pointer` impose une nouvelle session et reste soumise au réglage **Jeux · retenir la souris**. **Fenêtre déjà ouverte uniquement** désactive ce choix. Le mode normal reste inchangé.

Le compagnon identifie les profils de jeu par `game.app:` et leurs fenêtres directes par `game.class:` et `game.title:`. Pour ces profils, la compatibilité accrue utilise `game-isolated` avec `game.modes` et `game.isolated`. Vérifier la route, les droits et la cible au clic. Un profil modifié ou une capacité retirée interdit le lancement isolé sans repli automatique. Tester chaque parcours, l’indisponibilité du mode, le transfert entre écrans, les quatre coins de l’image et le retour au bureau.

`panelTrial.js` vérifie que seule la dalle interne non principale utilise une échelle différente de l’écran externe principal et de l’écran virtuel. `screens.js` permet de la désactiver explicitement pendant deux minutes, sans mémoriser l’essai. La restauration manuelle, à échéance ou à la désactivation vérifie les sorties et la géométrie avant de demander à Mutter un changement temporaire. En cas de modification concurrente ou de fermeture brutale du Shell, vérifier la disposition dans les réglages Écrans de GNOME.

Pendant l’essai, **Prolonger jusqu’à la fermeture du jeu** remplace le compte à rebours par le signal de fermeture de l’unique fenêtre de jeu reconnue. Le bouton de restauration reste disponible.

`gamePointer.js` utilise des barrières unidirectionnelles Mutter dans l’intersection du jeu reconnu et du moniteur. Activation dans Options en mode direct seulement. Les barrières limitent le passage du pointeur entre moniteurs, sans générer de mouvement relatif pour la caméra. Alt + Tab suspend les barrières, Super + Maj + F11 coupe le réglage. Aucun déplacement forcé du curseur. `prefs.js` propose séparément le réglage vidéo du compagnon pour les jeux compatibles. Les commandes locales propres à des applications restent accessibles dans le compagnon via `window-tools`.

Après authentification du compositeur KWin par le compagnon, le contrôleur laisse la surface Wayland de base recevoir le pointeur en plein écran. Le nom de sortie peut varier (WL suivi d’un tiret et d’un numéro). Une boîte de dialogue GNOME annule la relance du clic. Le contrôleur suit les ajouts et retraits d’enfants, les changements d’allocation et de réactivité de la surface de base et des couches de rendu, même sans changement de taille de la fenêtre. Seules les sous-surfaces interactives superposées aux mêmes coordonnées et de même taille sont rendues temporairement non réactives. Restauration lors de la perte de focus, du changement de plein écran ou de la désactivation. Cette adaptation dépend de la structure des acteurs de Mutter 51.

Avec **Options → Jeux · retenir la souris**, `isolatedPointer.js` observe le bouton gauche et Super toutes les 16 ms sur la fenêtre KWin active en plein écran identifiée par `IsIsolatedPointerClient`. Si cette méthode est absente, seule l’attestation `IsIsolatedGameClient` est admise. Une pression très brève peut être manquée. Si le compositeur est encore en cours de démarrage, trois vérifications supplémentaires sont espacées de 250, 750 et 4 000 ms. Une perte de focus annule l’attente. Pour un clic qui donne le focus, seule une première réponse en moins de 150 ms peut armer le bouton toujours enfoncé.

Au relâchement du clic dans la fenêtre, `SetIsolatedPointer(pid, true)` demande la capture native. Super demande la libération. Une perte de focus ou une désactivation annule les attentes et demande la libération du verrou actif ou en cours. Les réponses `locked` et `free` confirment l’état. Une réponse `pending` attend l’indication du titre de KWin. Une seule relance de capture est permise après 750 ms sans confirmation. Les avertissements sont espacés de dix secondes. Un refus ou une erreur ne déclenche jamais de simulation de touche.

Seuls `unavailable` ou l’absence de méthode permettent le repli sur le code physique Linux 97 (Ctrl droit), après vérification du focus, de la fenêtre et du titre anglais de KWin 6.8.4. Steam et le jeu partagent la même fenêtre composite. La confirmation du verrou côté KWin ne garantit pas la rotation dans le jeu.

`isolatedBounds.js` limite les effets de chaque compositeur authentifié au rectangle logique de sa sortie en plein écran. Les appels `begin(win)` et `end(win)` maintiennent cette limite pendant les sorties temporaires du plein écran pour le recalcul automatique ou le retour manuel. La découpe suit l’intersection du tampon avec la sortie courante, même si le cadre est décalé ou trop grand. Le module la retire pendant un glissement utilisateur, dans l’aperçu et à la désactivation. Il préserve toute autre découpe et ne transforme pas les pixels du client.

À la première apparition d’un nouveau jeu isolé en plein écran, `isolatedScale.js` demande le moniteur principal de GNOME après confirmation de son identité. Un déplacement de l’utilisateur annule la demande. Les applications isolées ordinaires, les fenêtres préexistantes et les réapparitions sont exclues. Cette précaution ne garantit pas que le jeu changera sa définition interne.

`isolatedScale.js` compare la largeur, la hauteur et l’échelle de la sortie d’arrivée à celles du départ. Il suit aussi les changements de définition sur place. Après 300 ms de stabilité hors déplacement et aperçu, il vérifie le compositeur via `IsIsolatedClient`. Si le cadre et le tampon correspondent à la sortie sans changement d’échelle, il conserve le plein écran. Sinon, il quitte temporairement le plein écran et le rétablit après 200 ms sur la sortie choisie. Mutter et KWin négocient la taille physique. Une géométrie inchangée ou un déplacement du pointeur seul ne déclenche aucune action. Un ancien compagnon peut encore attester un jeu isolé. La commande de secours **Options → Ramener le jeu isolé sur l’écran principal** ne traite qu’un seul compositeur de jeu identifié. Vérifier avec `PYTHONPATH=tests python3 -m unittest test_isolated_scale test_isolated_pointer test_menu`.

Vérifier l’absence d’action sur une autre fenêtre, la prise de focus, la rotation en jeu, les clics répétés sans libération, la libération par Super et la reprise au clic. Répéter après Alt + Tab, désactivation de l’option et sortie de l’aperçu.

Sur le poste à étendre, `displayLink.js` demande à `inputShare.js` de fermer le tube de vie de Lan Mouse et attend la sortie du compagnon avant de changer le mode RDP ou d’envoyer la demande. Au-delà de huit secondes, la demande échoue. Le poste qui ouvre Remmina ne reçoit pas cette instruction. La connexion entrante et le démarrage automatique du partage sont suspendus pendant la transition et tant que Mutter signale un connecteur logique Meta. Le premier relevé et les erreurs de lecture ne valent pas confirmation de retrait.

Après une demande, attendre une sortie virtuelle pendant 30 secondes, ou 150 secondes si l’autorisation distante est en attente. Après échec ou retrait stabilisé pendant deux secondes, seul un profil toujours sélectionné, de même poste, direction et identité, peut reprendre. Une réception à la demande nécessite une nouvelle demande. Vérifier l’annulation de la reprise, les refus et les changements de disposition avec `PYTHONPATH=tests python3 -m unittest test_menu test_display_link`.

Le pont local expose DisplayTransition en lecture seule pour le compagnon. Cette réponse booléenne protège aussi les lancements CLI du moteur pendant la négociation initiée par le menu. Voir le [banc EIS](../tests/rdp/README.md).

## Reprise des sessions

Dans Options, « Reprendre les sessions au démarrage » pilote le réglage partagé `restore-sessions`, activé par défaut. `sessionRestore.js` appelle RestoreWaypipe au chargement, toutes les dix secondes et lors des changements de session. Une pause est envoyée au verrouillage et à la désactivation sans démarrer de service. Le pont local SessionReady confirme la session utilisateur active et déverrouillée sans donner de droit de contrôle. Les délais de reconnexion et les identités des postes sont gérés par le compagnon. Chaque ligne de « Reprise des applications Waypipe » permet de retirer une application des reprises futures sans interrompre le processus. Vérifier la liste vide, le compagnon tardif, le verrouillage pendant une réponse et le retrait d’une seule application avec plusieurs postes présents.
