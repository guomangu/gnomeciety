# Compagnon utilisateur

`display_link.py` contrôle l’identité du pair et sa session. Si la découverte échoue temporairement avant une ouverture manuelle acceptée, seule la lecture est répétée. `backend.py` distingue une rupture avant l’envoi de display.connect d’une réponse perdue après envoi. Dans ce dernier cas, la commande peut avoir abouti et ne doit pas être rejouée dans cette session.

`input_layout.py` lit les moniteurs GTK et propose une position symbolique du poste distant. Il ne crée pas de sortie et n’ouvre aucune connexion. Son unique résultat accepté par le Shell est une des quatre directions.

`input_profiles.py` lie les profils de reprise à la cible SSH. `input_share.py` applique une attente progressive annulable avant acceptation du canal. Pendant une préparation automatique, une déconnexion SSH explicite peut déjà justifier une reprise. Après ARMED, une rupture SSH, une perte prolongée des battements ou un signal de veille ou d’arrêt distant permettent de recréer le canal après contrôle du profil. `input_power.py` observe [logind](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html) sur le récepteur. Une fermeture de la socket de réception coupe immédiatement les entrées. Le relais attend au plus 1,8 seconde un signal d’alimentation tardif. Le relais renvoie 75 pour une transition d’alimentation, 0 pour une fermeture normale. [OpenSSH](https://man.openbsd.org/ssh.1) renvoie 255 en cas d’erreur de transport (références consultées le 30 décembre 2026). Une reprise en réception peut utiliser un cache de portail privé associé à cette seule configuration.

`input_share.py` contrôle les droits et les deux clés gérées avant de réveiller la réception par RequestInput. Un profil de réception déjà en attente reste prioritaire. `input_engine.py` transmet ENTERED à la première entrée authentifiée du récepteur si le pair annonce cette capacité. Une ancienne version peut rester au stade ARMED. Le moteur adapte le protocole IPC de Lan Mouse 0.12.0 dans un espace réseau isolé. `connect` attend que le poste distant soit prêt pour une émission automatique. La reprise vérifie de nouveau le profil SSH avant chaque essai. Un arrêt manuel, un refus du portail ou une erreur avant ARMED après acceptation du canal met fin à la tentative. Les sessions actives attendent une réponse aux sondes sous 750 ms. La préparation admet quatre secondes. Seul le profil concerné est surveillé. `input-recent` retrouve les directions LAN qui correspondent encore à une identité SSH connue et à un fichier de jeton privé. Seuls le poste, le bord et l’empreinte sont retournés. `input_profiles.py` isole par empreinte les jetons de reprise de capture et de contrôle, y compris pour les lancements manuels. Voir [le guide](../docs/PARTAGE_ENTREES.md).

`window_share.py` obtient une fenêtre unique via le portail ScreenCast du poste source. Le client GTK affiché par Waypipe consomme la vidéo PipeWire de ce portail. Le choix est local à chaque partage, sans restauration automatique ni autorisation d’entrée. Une demande explicite `window_request=only` exige la capacité distante `window.share`. La préférence `prefer` autorise un lancement normal si aucune fenêtre n’est reconnue. Un ticket de partage ne passe pas par la commande de lancement Steam. La cible isolée utilise le type application pour ne jamais obtenir les droits de capture de souris d’un jeu.

`display_link.view_command` choisit la fiche RDP du poste demandé. Le mode remmina-target du compagnon ouvre la fiche sans connexion si les déclarations de source divergent. Les modes CLI précédents et la commande de connexion inverse sont distincts.

`core.py` gère le catalogue Gio, les autorisations, les requêtes et la simulation.
`backend.py` applique les contrôles de transport et sélectionne les adaptateurs.
Le catalogue décrit les applications visibles. Le pair résout les entrées graphiques via `catalog_launch.py` à la préparation et à la consommation du ticket. Les arguments sont issus du lanceur local. Les autorisations absentes sont refusées.

## Fenêtre du jeu isolé

À partir de 0.12.18 sur les deux postes, le client ajoute `isolated_game=true` au ticket du profil de jeu plein écran sans MangoHud. Le compagnon distant contrôle le raccourci Steam et le lancement privé par Waypipe avec `--xwls` et le même affichage Wayland. Pendant le lancement, `game_geometry.py` surveille dans un processus distinct les dépassements de la sortie unique via `wl_output` et redimensionne la fenêtre X11 du jeu vérifié. Si le cadre correspond déjà à la sortie physique, un seul enfant de rendu en débordement, aligné à son origine, peut être réduit après vérification de sa filiation. Depuis 0.12.19, la racine X11 doit correspondre au mode physique Wayland à chaque observation et juste avant chaque écriture. Tout écart suspend la correction et annule la preuve de transition. Un seul agrandissement est permis si ce même enfant remplissait le même cadre à l’ancienne définition stable, qu’au moins un axe physique augmente, même si l’autre diminue, et que le cadre a déjà adopté le nouveau mode stable. La preuve expire après cinq secondes, une perte de focus ou une filiation ambiguë. Une image réduite dans une surface déjà à la bonne taille échappe à ce contrôle géométrique. Le budget de deux essais se renouvelle après changement de sortie stabilisé ou dix secondes au bon format. Le processus s’arrête à la fermeture du canal du lanceur. Une version antérieure reste utilisable sans cette correction interne. Tester avec `python3 -m unittest discover -s tests -p 'test_game*.py'`.

## État local

- Configuration JSON v1 dans `$XDG_CONFIG_HOME/distributed-desktops/config.json`
  (par défaut `~/.config`). Écriture par remplacement atomique, fichier privé.
  Une version inconnue bloque la lecture et l’écriture. Aucune migration automatique.
- `hosts` associe chaque identifiant aux options sortantes. `peer_permissions`
  associe chaque valeur de `DD_PEER_ID` imposée côté hôte à ses opérations entrantes.
  Révoquer une cible sortante ne retire pas sa clé du serveur distant.
- SQLite v1 dans `$XDG_RUNTIME_DIR/distributed-desktops/state.sqlite`, repli sous
  `$XDG_CACHE_HOME` ou `~/.cache`. Utiliser le même environnement XDG pour le pair
  et l’auxiliaire Waypipe. La disparition de ce répertoire invalide tickets et historique.
  Le premier accès initialise les tables. Les accès purgent les tickets de 60 secondes
  et les réservations de 10 minutes expirés. Une réservation sans réponse interdit la
  répétition. Un ticket est consommé avant lancement, même en cas d’échec ultérieur.
- `waypipe_restore.py` conserve les reprises dans
  `$XDG_STATE_HOME/distributed-desktops-waypipe/restore.sqlite` (par défaut
  sous `~/.local/state`). Ce fichier privé contient identifiants de poste et
  d’application, profil graphique, cible, empreinte, identité du processus
  et état de blocage. Aucune commande, clé privée ou ticket n’y est enregistré.
- `DD_SIMULATE=1` emploie deux profils fictifs et une base séparée `demo.sqlite`.
  Pour isoler les essais, fournir des répertoires XDG temporaires privés. Vérifier
  depuis la racine avec `python3 -m unittest discover -s tests`.

## Bus de session

`service.py` expose Manager1 et SearchProvider2 sur le même objet. Imprimer
le contrat avec `python3 -c 'from dd.service import XML; print(XML)'`.
Les requêtes distantes quittent la boucle GLib via six threads, 64 tâches
au maximum. Une recherche rend immédiatement le cache en mémoire et
programme son actualisation après 60 secondes ou en cas de déconnexion.
Relancer la recherche après le premier chargement. Cancel annule seulement
les opérations en attente. Un lancement accepté ne prouve pas que la
fenêtre est apparue. La cible locale reste indicative.

Les lectures de catalogue en échec HOST_OFFLINE réessaient avec dispersion de 1 à 30 secondes pendant cinq minutes. Réouvrir Applications après suspension. La révocation annule la minuterie. Une action sans réponse reste de résultat inconnu.

Seul le propriétaire de `org.gnome.Shell` pilote `RestoreWaypipe` et
`ForgetWaypipe`. Les lancements Shell directs, isolés, avec capture demandée
ou en mode jeu deviennent éligibles après trois secondes de vie du processus.
Une préférence de miroir n’est retenue qu’en cas de lancement réel. Les miroirs
et redémarrages Steam sont exclus. Oublier garde la fenêtre courante ouverte.

Chaque appel actif réserve au plus trois postes simultanés et une application
par poste. La pause empêche de nouveaux départs. La reprise exige les droits
et la même identité SSH, un pont local et un pont distant `SessionReady`
déverrouillés. Le pair répond au `hello` avec `restore_probe` et vérifie aussi
la session à la consommation du ticket. Un incident de transport reporte
la reprise avec un délai croissant plafonné à une minute. Une sortie normale
vérifiée par une sonde des deux sessions ou un arrêt explicite retire la reprise. Un processus encore
vivant après redémarrage du compagnon empêche une seconde ouverture, sans
réattribuer les privilèges de capture à partir du PID enregistré.

Pour les écrans, `display-probe` vérifie le pair LAN et lit la session du pont. `extend-display --restore-pin` exige la même empreinte et exclut la synchronisation des identifiants. Le récepteur appelle RestoreDisplay sous accord local puis `screen-client --saved-only`. Un profil Remmina absent ou ambigu interrompt la reprise.

Le lanceur appelle cli.py. doctor.py ne conserve que les indicateurs et versions des sondes. Tester sans bus avec `./distributed-desktops demo` et `./distributed-desktops doctor --json`.

Le diagnostic appelle `dd-preflight` à côté du lanceur installé ou dans
`target/release` après `cargo build --release --locked --offline`. Il rejette
tout schéma ou état natif inattendu. Une sonde indisponible rend `null`
pour le prévol et les comptages non observables. Une sortie vide réussie
de `ip` vaut zéro. Pour les unités utilisateur, `unavailable` indique que
l’état n’a pas pu être lu et `inactive` une réponse explicite de systemd.

Avec doctor --route, link rapporte le lien physique via sysfs, même si la route reste inconnue. Un lien actif ne prouve aucune connexion au pair.

## Transport

Pour un hôte réel, `backend.py` contrôle la route directe et demande au
[planificateur Rust](../crates/preflight/README.md) les arguments OpenSSH.
Compiler avec `make native` après modification du code Rust. Sans binaire,
le transport SSH est indisponible. La simulation reste autonome. Renseigner
une identité de contrôle absolue et, pour `app.prepare`, une seconde
identité Waypipe distincte. Le service ne crée aucune clé et n’approuve
aucune empreinte.

readiness.py prépare check-host. Le contrôle passif appelle le constructeur d’arguments et vérifie la route sans démarrer SSH. --connect négocie les capacités du canal de contrôle. Les métadonnées des identités sont aussi vérifiées dans backend.py lors des appels directs. Un refus de préparation produit un rapport sans adresse ni chemin.

## Édition ciblée

`distributed-desktops profiles` lit les profils sortants locaux, sans afficher
les droits entrants. Sa sortie contient les identifiants, adresses et chemins
de clés et ne doit pas être jointe à un diagnostic. `save-host ID` attend
sur stdin le profil complet en JSON UTF-8 (64 Kio maximum). Une valeur vide de `waypipe_key` est traitée comme une absence de clé.
Le lancement d’applications exige toujours une clé distincte. Le mode
`--replace` exige que le profil existe déjà. La création refuse les doublons.
La modification prend le verrou avant lecture et remplace atomiquement le
fichier validé. La dernière édition du même profil l’emporte. Les autres
profils et les droits entrants sont préservés. Le service écarte le cache du
profil modifié à la prochaine lecture de la configuration. Aucun test SSH
ne résulte de la commande d’enregistrement.

## Pont de session

Le pair appelle Bridge1 seulement après contrôle des droits. Il respecte
une adresse de bus Unix explicite. Depuis SSH sans adresse, il vérifie
le répertoire privé du même UID et le propriétaire du socket
`/run/user/UID/bus`. Aucun démarrage de session ni recherche d’un autre
utilisateur. L’absence de bus (`SESSION_BUS_UNAVAILABLE`), de Shell
(`SHELL_UNAVAILABLE`) ou d’objet exporté (`BRIDGE_UNAVAILABLE`) se
distingue d’un délai (`BRIDGE_TIMEOUT`). Un délai ne prouve pas l’échec
d’une activation. Relire les bureaux avant toute nouvelle action.

bridge_doctor.py teste la détection et la lecture locale avec doctor --bridge. workspaces list HÔTE --diagnose ne retourne que le nombre de bureaux ou un code et une action de diagnostic. Aucun titre, identifiant de session ni détail d’erreur brut.

## Autorisation de changement de bureau

`workspace-access incoming ID show` consulte les droits d’un pair reçu.
Pour un hôte cible, employer `outgoing`. Remplacer `show` par `allow`
pour ajouter `workspace.activate` si la lecture existe déjà, ou par
`deny` pour retirer ce droit, même si la lecture a déjà été retirée.
Seule la configuration locale est visée. La réponse JSON distingue
`read`, `activate` et `changed`. L’opération ne crée aucune identité
et ne change aucun réglage de l’extension.

switch.py sélectionne la position actuelle à partir de 1 et utilise la session, la révision et l’identité du bureau. Aperçu par défaut. Avec --apply, le client demande « oui », relit la liste, soumet une seule activation, suit le statut puis vérifie la cible active. Les cas incertains ne sont jamais rejoués. Le mode simulation demandé par le CLI refuse un service réel.

## Identification des versions

`__init__.py` fournit la version du compagnon
affichée par `--version`. Le champ `v` du protocole reste indépendant.
`doctor --json` indique `version` et `installation` selon le répertoire
du module réellement chargé. Les valeurs `system`, `user`, `checkout`
et `other` ne divulguent pas le chemin. Un emplacement système ne prouve
pas à lui seul que les fichiers proviennent d’un RPM intact.

Le pair peut annoncer sa version en réponse à `status`. Seul
`check-host ID --connect` contacte le pair et inclut `peer_version` dans
ce diagnostic. Une version absente ou invalide donne `null`. Les permissions
et la réponse du protocole déterminent la disponibilité du pair.

## Identité de ce poste

`identity` renvoie le nom de la machine, le compte de la session, les
IPv4 privées RFC 1918 avec leurs interfaces et, si elle est disponible,
l’empreinte de la clé publique Ed25519 du serveur SSH. Les adresses
inaccessibles sont représentées par `null`, une liste vide signifie
qu’aucune adresse admissible n’a été trouvée. La commande ne teste
aucun accès distant. Sa sortie identifie le poste et reste distincte
des diagnostics anonymisés. Ne la transmettre qu’au poste de confiance.

## Clés clientes et invitations

`pairing.py` traite les actions de `pair`. Les paramètres sont un objet
JSON sur stdin, sauf pour `pair list`. Seule la commande send contacte un
serveur. `key` prépare une identité de contrôle. `invite` utilise le profil
sortant existant et l’adresse privée source. `inspect` valide la structure
publique sans accord. `accept` exige la concordance des empreintes et de
la source et ajoute des droits au pair. `rights` remplace ses permissions.
`revoke` retire le pair et les lignes dédiées reconnues.

`pair_keys.py` crée des identités Ed25519 dédiées sans phrase secrète
dans ~/.ssh uniquement après demande. Il vérifie les permissions et la
correspondance avec le fichier .pub. Pour les clés OpenSSH chiffrées,
la vérification compare l’empreinte publique intégrée, sans demander
la phrase secrète. Charger la clé dans l’agent SSH pour l’utilisation. Aucun contenu
privé ne figure dans les invitations. La clé de contrôle impose la
commande du pair. La clé Waypipe ouvre un shell complet et autorise le
transfert de ports depuis la source indiquée. Les droits du compagnon
ne confinent pas ce shell.

Le remplacement de authorized_keys et celui de la configuration sont
deux opérations séparées. Après un échec, vérifier les deux fichiers.
Les lignes externes ou modifiées ne sont pas retirées automatiquement.
Ne pas publier les invitations ni les rapports contenant les adresses.

`inbox.py` dépose dans la base de session une demande publique pour dix
minutes par pair connu. `pair send` utilise le canal de contrôle LAN avec
droit de lecture. `pair list` lit la boîte et `pair dismiss` rejette une
demande. L’acceptation locale compare l’invitation et son jeton au dépôt.
Une erreur d’écriture du profil déclenche une tentative de restauration
des autorisations ajoutées si le fichier est resté inchangé.

`trust.py` vérifie une clé publique serveur et son empreinte avant ajout
dans known_hosts, sans remplacement. `waypipe_check.py` teste sur demande
le contrôle puis le compte interactif avec une commande fixe. Aucune
fenêtre n’est lancée par le test.

## Reconnexion

Dans `check-host`, `control_ready` distingue les prérequis de contrôle
des besoins de lancement. Sans `--connect`, le diagnostic reste local.
Avec cette option, une clé Waypipe manquante ne bloque pas la demande
de statut au pair. `ready` couvre l’ensemble des prérequis demandés.
Vérifier les droits effectifs avant toute action et tester séparément la
connexion interactive. `SSH_AUTH_DENIED` indique une authentification
refusée, `SSH_REFUSED` un refus de connexion et `HOST_OFFLINE` un hôte
injoignable. Aucun texte brut de SSH ne figure dans ces codes.

## Diagnostic des lancements

Le droit sortant manquant donne `PAIR_WAYPIPE_FIRST`. Une absence de
`app.prepare` dans les capacités annoncées donne
`WAYPIPE_INVITATION_REQUIRED`. Réutiliser le profil et vérifier les droits
du pair avant d’envoyer une nouvelle invitation. Une ancienne version qui
ne reconnaît pas `waypipe-tools` peut produire `PEER_UPGRADE_REQUIRED`.
Une application prise en charge mais absente du catalogue de l’hôte
donne `APP_NOT_FOUND`, sans création de ticket.

Le client surveille la sortie initiale de Waypipe pendant trois secondes
ou 22 secondes pour une relance Steam. `START_REQUESTED` confirme la transmission
sans garantir l’apparition d’une fenêtre. Après ce délai, une sortie en erreur
de Waypipe produit dans le journal du service le message `Waypipe late failure`
avec un code prédéfini, sauf arrêt demandé. Le client ne relance rien.
Les tests de `test_waypipe.py` remplacent le
transport, les processus et le catalogue par des doublures locales.

Le signal SearchLaunchFailed transmet le code d’échec d’un lancement issu de la recherche. Le journal du service conserve seulement certains codes Waypipe prédéfinis, sans commande, cible, clé ni sortie SSH.

`suggest-interface IP` interroge uniquement la table de routage locale pour une IPv4 privée sur liaison directe. Une valeur nulle laisse la saisie manuelle disponible. Le transport vérifie encore la route au moment de la connexion.

`screen-addresses` donne l’alias du pair et l’IPv4 locale des interfaces LAN ayant une seule adresse privée. Cette commande locale ne vérifie pas le service RDP. Sa sortie est destinée au panneau, à exclure des diagnostics publics.

## Extension RDP

`extend-display ID` vérifie le pair LAN puis prend le même verrou exclusif `dd-input.lock` que les deux sens de Lan Mouse. Le verrou couvre le contrôle des sorties actives de Mutter, la synchronisation RDP éventuelle et l’envoi de la demande. Un verrou occupé ou une sortie Meta active avec une sortie physique renvoie `BUSY`. Le Shell gère l’attente après la réponse distante. Les sessions entièrement virtuelles restent utilisables pour les bancs. `display_link.py` prend la source dans SSH_CONNECTION et appelle ConnectDisplay sur le pont déverrouillé. Après accord, le Shell démarre `screen-client` localement pour joindre le profil Remmina correspondant ou ouvrir une URI RDP. Plusieurs profils correspondants imposent une sélection manuelle.

## Jeu et débit

`link_stats.py` échantillonne les compteurs de l’interface physique du profil sans émettre de trafic. `game.py` lit les choix locaux via `shell_settings.py`, négocie H.264 avec le pair et demande la cadence au lancement de Steam ou de Borderlands. Waypipe 0.11.2 exprime bpf en bits par image, ce qui donne une cible de 60 Mbit/s à la cadence configurée sur les tampons encodables. Il n’y a pas de bridage de l’interface. Références consultées le 28 décembre 2026 — manuel local waypipe(1), [DXVK](https://github.com/doitsujin/dxvk/blob/master/dxvk.conf) et [MangoHud](https://github.com/flightlessmango/MangoHud/blob/master/data/MangoHud.conf).

`display-access` utilise le même schéma que le Shell. Le mode allow remplace l’accord de cet alias, sans toucher aux autres pairs ni au fichier SSH. Le mode show distingue un profil enregistré d’une connexion directe.

`rdp_sync.py` limite la mise à jour au partage de bureau GNOME et au profil Remmina autorisé. Le prévol SSH précède la lecture du trousseau. Le pair retire la valeur du message avant validation et mise en cache. Tester avec `python3 -m unittest discover -s tests -p test_rdp_sync.py` depuis la racine. Contrats consultés le 28 décembre 2026 pour GNOME Remote Desktop 51.1 et Remmina 1.4.44, à confirmer sur les postes avec les [sources GNOME](https://github.com/GNOME/gnome-remote-desktop/blob/main/src/grd-credentials-libsecret.c) et le [module Secret Remmina](https://gitlab.com/Remmina/Remmina/-/blob/master/plugins/secret/src/glibsecret_plugin.c).

`screen-client` renvoie le nom du profil à l’extension locale pour reconnaître la fenêtre Remmina. La réponse SSH de `display.connect` reste limitée à l’état de la demande.

`waypipe_sessions.py` suit les groupes locaux démarrés par le compagnon. `IsWaypipeClient` vérifie que le processus Wayland local appartient à une session suivie et exécute le même binaire. La méthode renvoie un booléen, sans associer la fenêtre à un profil distant. Voir [le contrat](../docs/bus.xml).

`bridge_doctor.py` rapporte la version chargée et la délégation indépendamment du partage de bureaux. `steam_launch.py` reconnaît les raccourcis natifs locaux pour le jeu 49520, vérifie Steam et Xwayland Satellite et reconstruit une commande fixe avec -NoLauncher. La sonde game_cloud_prompt filtre la dernière action récente de 49520 dans console_log.txt sans transmettre le texte du journal. `waypipe-check` expose la détection et l’état de Steam sans transmettre les chemins ou les commandes.

Dans les deux modes, la vidéo est demandée avec `--video=h264,bpf=…`. Le débit cible utilise la cadence du profil de jeu ou 60 images/s comme référence sans limiter les applications. Le compagnon échoue avec `VIDEO_UNAVAILABLE` si la sonde locale échoue ou si le pair indique une incompatibilité. Les anciens pairs renvoient `game_video=false` pour toute application hors jeu. Sans le nouveau champ `video_supported`, Waypipe doit alors traiter directement la demande H.264. Aucune relance sans vidéo. Vérifier les deux postes via `distributed-desktops waypipe-check HOTE`, puis lancer les tests `test_game.py` et `test_game_isolation.py`.

La cible locale Launch `app-isolated` ouvre une sortie KWin plein écran par lancement Waypipe, sans taille ou échelle imposée. GetSnapshot annonce `app.isolated`, `app.safe` et `app.pointer` avec le droit `app.prepare`, Wayland, `dbus-run-session`, `kwin_wayland` et `waypipe`. Une application Wayland native peut démarrer sans Xwayland Satellite. Les clients X11 en ont besoin. La cible ne demande ni profil jeu, ni relance Steam, ni capture de souris. Les vérifications du catalogue et le traitement des raccourcis par le pair restent identiques au lancement normal. Une instance déjà ouverte sur un autre affichage peut refuser le lancement. Vérifier avec `distributed-desktops launch HOTE org.gnome.Calculator.desktop --target app-isolated`, puis comparer au lancement sans cible.

**Normal · Waypipe** conserve la cible `current`. **Compatibilité accrue · plein écran isolé sans MangoHud** utilise `app-isolated`, sa variante locale `app-isolated-pointer` sur choix explicite, ou `game-isolated` pour le profil de jeu dédié. Les cibles isolées conservent H.264 et retirent les variables d’activation de MangoHud. Le client prépare KWin dans une copie nettoyée de son environnement et préfixe la commande distante de consommation du ticket par des arguments `env` constants dont `DISABLE_MANGOHUD=1`. Le ticket et le format de la requête restent compatibles avec la version 0.12.8. Le compagnon 0.12.15 filtre aussi les entrées MangoHud héritées de `LD_PRELOAD` et `VK_INSTANCE_LAYERS`. Un hôte plus ancien ne dispose pas de ce filtrage complémentaire. Une application ou un lanceur qui réactive lui-même une surcouche reste hors de ce contrôle. Vérifier avec `python3 -m unittest discover -s tests -p 'test_game_isolation.py'`.

Les indices locaux `game.app:`, `game.class:` et `game.title:` du compagnon décrivent les raccourcis et fenêtres du profil spécialisé. Ils ne confèrent aucune autorisation et ne prouvent pas la présence du jeu sur le pair. Les champs `game_shortcut` et `game_running` de `waypipe-check` traduisent les sondes historiques de ce profil.

Les cibles Launch `game-720p` (fenêtre 1280 × 720) et `game-1080p` (plein écran 1920 × 1080) exigent le raccourci 49520. Elles demandent `-NoLauncher` sans enveloppe MangoHud, sans fermeture implicite de Steam. Le service local ajoute `game.modes` à GetSnapshot si app.prepare est accordé. L’hôte du jeu doit confirmer le mode demandé avant utilisation du ticket.

Pour adapter la définition, `IsIsolatedClient(u) → b` reconnaît le KWin d’une application ou d’un jeu isolé actif. Le retour manuel sur le moniteur principal utilise `IsIsolatedGameClient(u) → b`, limité au profil de jeu explicite. `IsIsolatedPointerClient(u) → b` autorise ce profil et les lancements locaux `app-isolated-pointer`. Un raccourci de jeu lancé comme application ordinaire ne donne pas ces droits. Les trois contrôles vérifient que le PID Wayland fourni par Mutter est un enfant direct du `dbus-run-session` suivi. Le compagnon vérifie les exécutables système, le groupe de processus et la session. Si les capacités de KWin empêchent de lire son lien `/proc/PID/exe`, une attestation supplémentaire établie depuis le lanceur identifié par `SO_PEERCRED` avant transmission du ticket est indispensable. Un lancement direct, un arrêt en cours ou une identité incertaine donnent une réponse négative. KWin utilise la locale C pour ses indications de capture. Le lanceur restaure la variable LANGUAGE avant Waypipe. Tester avec `python3 -m unittest discover -s tests -p 'test_waypipe_sessions.py'` puis vérifier le contrat dans `test_bus.py`.

Seul le propriétaire D-Bus courant de `org.gnome.Shell` peut demander `app-isolated-pointer` ou `SetIsolatedPointer(ub) → s`. Le premier choix ouvre une nouvelle application, y compris Steam, sans demande de fenêtre existante ni préférence envoyée au pair. Le journal indique `Waypipe app-pointer`. Pour la commande de capture, le service revérifie le PID, sérialise les actions par ordre d’arrivée hors de la boucle GLib et expire les demandes de capture retardées. Les réponses sont `pending`, `locked`, `free`, `denied`, `error` ou `unavailable`. Seule cette dernière permet un repli clavier. Un miroir en lecture seule reste exclu.

Sur le poste local, GetSnapshot annonce aussi `game.isolated` si Wayland, `dbus-run-session`, `kwin_wayland`, `waypipe` et `xwayland-satellite` sont disponibles. La cible locale `game-isolated` transmet au pair le profil existant `game-1080p` sans enveloppe MangoHud avec H.264 demandé à Waypipe. Une réponse sans Xwayland Satellite ou sans confirmation du profil interrompt le lancement. Aucun repli vers le bureau normal.

Après acceptation locale du lancement, `distributed-desktops logs` indique par exemple `Waypipe game fps=60 video=h264 mode=isolated` ou `Waypipe app video=h264 mode=direct`. Le champ `video=h264` désigne une demande pour les tampons DMA-BUF compatibles. Il ne confirme pas l’encodage de chaque image. Seul `mode=isolated` identifie le passage par le compositeur imbriqué. Cette ligne ne contient ni identifiant, ni hôte, ni commande, ni ticket. Elle ne prouve pas que le jeu distant a fini de démarrer ou que son rendu est visible.

`game_isolation.py` place le client Waypipe dans KWin imbriqué sur un bus privé. KWin crée une seule sortie. La définition et l’échelle initiales sont négociées. Pour le jeu isolé attesté, le contrôleur envoie au lanceur un mode confirmé par deux observations concordantes de la sortie et de la racine X11. Le lanceur attend au plus une seconde, puis conserve le préréglage 1080p en l’absence de preuve. La taille détectée ne modifie que les arguments de lancement. La synchronisation facultative du fichier de configuration reste liée au préréglage. GNOME reste maître du plein écran extérieur. Toutes les fenêtres de cette instance Steam partagent la sortie imbriquée. Il s’agit d’une isolation d’affichage, sans cloisonnement du compte utilisateur. Le ticket et les arguments SSH sont transmis directement au processus de session par un socket Unix abstrait à usage unique après contrôle de l’UID, de la session et du groupe de processus. Le lancement est refusé si le nom du socket Wayland imbriqué diffère. Le groupe est supervisé par `waypipe_sessions.py`. La commande de session de [KWin](https://invent.kde.org/plasma/kwin/-/blob/master/src/main_wayland.cpp) est découpée en arguments et ne transporte que le lanceur Python local. Vérifier les options par `kwin_wayland --help` (6.8.4 sur le Dell) puis exécuter `python3 -m unittest discover -s tests -p test_game_isolation.py`. En session réelle, vérifier la visibilité du jeu et de Steam, le déplacement entre moniteurs, les clics et la sortie de Steam.

Pour le raccourci 49520, les cibles `restart-steam` et `restart-steam-plain` demandent une fermeture normale de Steam si déjà actif. Seul un pair annonçant `guarded_restart` peut recevoir la commande de relance. À la préparation et juste avant la fermeture, la détection de Borderlands 2 ou d’un processus marqué par un identifiant Steam positif bloque cette action. Si des environnements sont illisibles ou tronqués et que la sonde reste indéterminée, `STEAM_CHECK_FAILED` bloque la relance. Vérifier les parties en cours et fermer Steam manuellement sur l’hôte avant de choisir le mode voulu. Une application sans marqueur peut rester invisible. Le compagnon vérifie le droit app.prepare, la commande locale, le ticket unique et les affichages avant de demander la fermeture. La confirmation est côté client. Un client autorisé à lancer des applications peut aussi demander cette action. Aucun arrêt forcé en cas de délai dépassé.

Par défaut, la commande du jeu 49520 demande une fenêtre 1280 × 720 sans écrire de réglages Steam. Dans waypipe-check, borderlands_running est un indice basé sur le nom du processus du compte distant. Il peut manquer un exécutable renommé. Aucune donnée de fenêtre ou ligne de commande distante ne transite.

`steam_probe.py` recherche l’exécutable, Launcher.exe et deux marqueurs Steam exacts dans les processus du compte. Pour les seuls processus marqués 49520, le nom de programme dans `argv[0]` complète la détection sous Wine. `game_helper` indique un processus marqué dont ni le jeu ni le lanceur ne sont reconnus. Un nom inconnu peut donc entrer dans cette catégorie. Seuls des booléens sont transmis. Une vérification partielle sans preuve positive donne `null` au client pour la sonde indéterminée.

`steam_events.py` lit les 128 derniers Kio par chemin du journal gameprocess_log. Il retient les cinq dernières minutes, à partir de la seconde du dernier lancement demandé via le raccourci sur ce compte. Cette borne utilise la date du fichier vide `launch-49520` dans le répertoire privé des tickets de l’hôte du jeu. Si le fichier manque, seule la limite de cinq minutes s’applique. Un journal de suivi reconnu sans événement correspondant donne `false`, un journal inaccessible ou sans ligne de suivi reconnue donne `null`. La fin du suivi peut concerner un auxiliaire. Le mode de comparaison sans MangoHud conserve les variables DXVK et VKD3D.

`window_tools.py` est réservé au CLI local. `window-tools float-game` sauvegarde puis complète les règles O-Tiling, `exclude-blur` ajoute deux exceptions si le flou global est actif. `codex_frame.py` ajuste ponctuellement une seule fenêtre Codex XWayland visible via xprop et libX11, pour une sortie Meta unique sans rotation ni miroir. Aucun droit réseau supplémentaire.

`game_display.py` synchronise uniquement les quatre champs vidéo de SystemSettings sur demande locale persistante du poste qui exécute le jeu et pour les deux profils explicites. Préfixe Proton standard 49520 uniquement, sauvegarde initiale dans `~/.local/state/distributed-desktops/WillowEngine-before-profiles.ini.bak`. Sans fichier compatible, le profil peut être ignoré (absent) ou refusé (malformé). Le lancement générique ne synchronise rien.

Le transport local de [capture native](../native/README.md) est dans native_pointer.py. Tester la transition vers RDP sans ouvrir de connexion réelle avec `test_display_link.py` et `test_input_share.py`.

Avant de démarrer le moteur, le compagnon interroge aussi DisplayTransition sur le pont local pour couvrir le délai entre la réponse SSH du menu et l’apparition de l’écran. Une ancienne extension sans cette méthode conserve la vérification des sorties et du verrou. Une erreur de transport interrompt la tentative.
