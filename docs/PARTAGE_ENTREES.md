# Clavier et souris entre le Dell et l’Acer · 0.12.39

Le Dell garde ses périphériques. Sur l’Acer, regardez directement la dalle physique et laissez le bureau local visible. Le clavier suit le pointeur. Aucun écran, son, fichier, presse-papiers ou fenêtre ne transite par ce partage. La session de l’Acer reste indépendante. Le partage donne le contrôle de **toute la session ouverte** à l’autre utilisateur, y compris la possibilité de lancer des programmes.

[Étendre l’écran depuis le menu](ASSISTANT.md#transition-entre-le-partage-des-entrées-et-rdp) suspend ce partage avant de créer la sortie virtuelle. Après fermeture de Remmina, la reprise automatique reste limitée au profil sélectionné.

Si le Dell finit de démarrer avant l’Acer, conserver un seul profil émetteur sur le Dell et attendre l’ouverture puis le déverrouillage de l’Acer. Si le bureau étendu s’ouvre automatiquement, le partage des entrées vers le bureau local de l’Acer est suspendu pour la durée de cette connexion. Fermer le bureau étendu pour retrouver le bureau local de l’Acer. Attendre la reprise du profil sélectionné ou utiliser **Relancer maintenant**. Les autorisations GNOME peuvent rester enregistrées pendant la suspension.

## Préparer les deux postes

1. Utilisez GNOME 51 Wayland et le [même RPM 0.12.39](../README.fr.md#installation-avec-dnf) sur les deux ordinateurs, puis rouvrez les sessions.
2. Vérifiez que le Dell utilise la route LAN directe et que l’Acer lui a déjà accordé le lancement d’applications avec les clés de contrôle et Waypipe de l’appairage Ordinateurs. Un simple accès au catalogue ou une clé SSH générique ne suffit pas. Cette vérification ne lance aucune application Waypipe.
3. Le RPM x86_64 inclut [Lan Mouse 0.12.0](https://github.com/feschber/lan-mouse/releases/tag/v0.12.0) dans le dossier privé du compagnon. Bubblewrap est requis par DNF. N’ouvrez pas le port UDP 4242 et ne démarrez pas Lan Mouse séparément. La commande `which lan-mouse` peut ne rien afficher. Pour vérifier la copie intégrée, utilisez `/usr/libexec/distributed-desktops/lan-mouse -V`. Le ZIP seul ne fournit pas le moteur.

## Démarrer

1. Sur l’Acer, minimisez Remmina ou changez de bureau pour ne pas renvoyer la saisie vers le Dell. Fermez les autres clients de contrôle distant. Gardez un clavier physique de secours accessible.
2. Laissez l’extension active et la session de l’Acer déverrouillée. La réception démarre à la demande et affiche le nom du poste associé. Aucune action dans le menu de l’Acer n’est nécessaire.
3. Sur le Dell, choisissez **Ordinateurs → Acer → Partager clavier et souris**. La fenêtre **Placer le poste distant** montre en bleu la disposition locale. Faites glisser la tuile verte du côté où vous voyez l’Acer ou utilisez les boutons Gauche, Droite, Haut et Bas. Cliquez sur **Démarrer le partage**. Fermer la fenêtre annule le choix. Le plan représente la direction du passage, sans créer de moniteur Mutter. La taille de la tuile est symbolique. Le choix porte sur le bord du bureau entier. Il ne délimite pas un segment particulier d’un écran.
4. Si GNOME demande une autorisation, vérifiez-la sur le poste concerné. Lan Mouse demande la capture aussi sur l’Acer pour gérer le bord de retour. Il peut inclure le tactile dans la demande de capture. Les périphériques demandés pour l’émulation sont le clavier et le pointeur. Aucune image n’est demandée. Annulez en cas de demande inattendue. Après 90 secondes de préparation inachevée, recommencez depuis le Dell.
5. Sur le Dell, **Tester le passage** indique le bord configuré. Sur l’Acer, **En attente du pointeur** indique que le moteur est armé. Franchissez une partie extérieure du bord, hors jonction entre écrans locaux. **Passage détecté** confirme la première entrée signalée par le récepteur avec les deux postes mis à jour. Ce témoin ne garantit pas la livraison de chaque saisie. Vérifiez le clavier dans deux éditeurs vides. Franchissez le bord inverse pour revenir. Le clavier dans la barre supérieure signale une session, y compris l’attente. Il ne garantit pas la position du curseur.

## Si le clic semble sans effet

- Contrôlez la version dans **Mon identité** et avec `distributed-desktops --version` sur chaque ordinateur. Fermez et rouvrez la session GNOME après une mise à jour. La version 0.12.25 utilisait deux sous-menus imbriqués dont l’ouverture pouvait refermer le menu du poste.
- Pour tester uniquement la fenêtre depuis un terminal graphique, exécutez `distributed-desktops input-layout acer right` en remplaçant acer par l’identifiant local. La commande affiche la direction choisie et ne démarre aucun partage. Le bouton reste désactivé si le moteur manque.
- En cas de refus, contrôlez les accès entrants sur l’Acer. Le droit de lancement et les deux clés gérées doivent correspondre au Dell et à son adresse actuelle. Une réception en cours ne peut pas être remplacée. Après **Arrêter le partage** sur l’Acer, les nouvelles demandes sont bloquées pendant 30 secondes.

## Enregistrer et démarrer automatiquement

Sur le Dell, choisissez une seule des méthodes suivantes.

- **Partage déjà utilisé, même arrêté** — Ouvrez **Ordinateurs → Options → Clavier et souris au démarrage**. Choisissez **Activer au démarrage · acer · Bord gauche** si l’Acer est placé à gauche. L’extension retrouve les directions pour lesquelles la clé SSH correspond toujours au profil LAN et un jeton de capture privé existe. Cette sélection ne lance aucune connexion immédiate.
- **Nouveau partage ou absence de direction proposée** — Ouvrez **Ordinateurs → Acer → Partager clavier et souris**, placez l’Acer et cochez **Lancer aussi ce partage à l’ouverture de session**. Cliquez sur **Démarrer le partage**. Le choix est enregistré seulement lorsque le moteur est prêt et l’identité vérifiée. Annuler ou échouer laisse le démarrage précédent intact.
- **Partage en cours** — Dans les mêmes options, cliquez sur **Activer au démarrage**. Pour conserver le profil sans l’activer, utilisez **Enregistrer le partage en cours**. Pour un profil déjà enregistré, choisissez **Utiliser à chaque démarrage**.

La mention **Au démarrage** indique le profil sélectionné. Si elle est affichée avec le bon poste et le bon bord, le démarrage est déjà actif. La réception à la demande sur l’Acer suffit pour un appairage complet. Prérégler la réception sur l’Acer reste facultatif et nécessite les mêmes droits.

- Plusieurs configurations peuvent être enregistrées. Une seule est sélectionnée par poste. **Relancer maintenant** lance un essai ponctuel avec le profil enregistré. **Désactiver le démarrage automatique** conserve la configuration. **Oublier cette configuration** la retire et demande l’effacement de son éventuel jeton de restauration local.

À la prochaine activation de l’extension, notamment à l’ouverture de la session utilisateur, le menu lance automatiquement le profil sélectionné. L’aperçu Activités initial peut rester ouvert. Les deux sessions doivent être ouvertes et déverrouillées. La connexion au compte GNOME reste nécessaire. Aucun démarrage de service de saisie avant connexion. Le réglage de démarrage et l’autorisation système sont indépendants.

### Mémorisation des autorisations GNOME

Après mise à jour des deux postes, faites une première liaison complète avec le bord voulu. Si une case de mémorisation est proposée, activez-la sur les deux machines. Le premier accord donné aux anciennes versions ne peut pas être récupéré rétroactivement. Arrêtez puis relancez le même partage pour vérifier la reprise avant de redémarrer.

Le moteur adapté demande la persistance au [portail de capture v2](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.InputCapture.html) des deux postes et au [portail de contrôle](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) de l’Acer. Si GNOME délivre un jeton, le moteur le présente au prochain lancement et le remplace après utilisation. La reprise peut alors se faire sans clic. Un portail ancien, un refus de mémorisation, une révocation, un changement de profil ou un cache indisponible peuvent imposer un nouvel accord. Le programme ne clique jamais sur une boîte de dialogue.

Les jetons restent dans le cache privé du profil local. **Oublier cette configuration** les efface pour ce profil. Pour effacer tous les jetons locaux sans retirer les profils, arrêtez le partage puis ouvrez **Options → Clavier et souris au démarrage → Effacer les autorisations mémorisées** sur chaque poste. Désactivez aussi le démarrage si vous ne souhaitez plus recevoir de demandes. Les autorisations du système et l’appairage se gèrent séparément.

### Si l’Acer démarre après le Dell

Le profil automatique du Dell attend sans limite de durée. L’Acer peut être éteint à l’ouverture de session du Dell. Il suffit ensuite de démarrer l’Acer et d’ouvrir sa session GNOME avec l’extension active. La réception à la demande se lance dès le prochain essai réussi. Aucun redémarrage de l’extension ni profil de réception programmé sur l’Acer n’est nécessaire pour un appairage complet.

La ligne **Arrêter le partage** indique l’étape en cours.

- **En attente du réseau** — L’interface, le câble ou le service SSH est indisponible.
- **En attente de GNOME** — SSH répond. Le pont de l’extension distante doit être disponible.
- **En attente du déverrouillage** — La session distante doit être active et déverrouillée.

Les pauses entre deux essais sont de 2, 4 puis 8 secondes, en plus du temps de connexion. Un changement d’étape ramène la pause à 2 secondes. Le verrouillage du Dell suspend une attente automatique. Son déverrouillage la reprend pour le même profil. Le verrouillage pendant un partage déjà établi met fin au partage.

**Arrêter le partage** annule l’attente pour cette ouverture de session. **Désactiver le démarrage automatique** annule aussi les prochaines reprises. Un refus d’accès, une identité modifiée ou un poste occupé arrête les essais. Un refus du portail arrête également les essais.

### Si l’Acer redémarre ou se met en veille

Si GNOME répond avant de connaître la disposition des écrans ou si le récepteur met du temps à créer sa socket, l’émetteur automatique attend. Un verrou local encore pris avant l’ouverture du portail déclenche des pauses croissantes de 2 à 60 secondes, annulables dans le menu. Un poste distant réellement occupé reste un arrêt. Voir la [recette du redémarrage distant](ASSISTANT.md#redémarrage-du-seul-poste-distant).

Dès que le partage est prêt avec une identité vérifiée, le Dell peut récupérer la liaison après une rupture SSH, une mise en veille ou un redémarrage de l’Acer, même pour un partage lancé à la main. Le pointeur revient sur le Dell. Le menu affiche **Reconnexion au poste…**. Le Dell attend le réseau puis une session GNOME ouverte et déverrouillée sur l’Acer. Il ne réveille pas la machine et ne la déverrouille pas. GNOME peut redemander son accord si le portail ne restaure pas l’autorisation.

Une fois **Tester le passage** affiché, franchissez à nouveau le bord choisi. Le nouveau canal ne rejoue aucune saisie de l’ancien. Un arrêt volontaire sur l’un des postes met fin au partage. L’option de démarrage automatique sert à retrouver le profil quand le Dell lui-même redémarre.

**Si l’identité a changé**, vérifiez la clé de contrôle et l’adresse autorisée sur le récepteur, puis le profil réseau et les clés SSH connues sur l’émetteur. Refaire une session manuelle et enregistrer à nouveau le profil seulement après vérification. L’enregistrement côté Dell exige une entrée locale dans ~/.ssh/known_hosts. Ne désactivez pas le contrôle de la clé d’hôte.

## Reprendre le contrôle

Sur le Dell, pressez ensemble **Ctrl gauche + Alt gauche + Maj gauche + Super gauche** pour libérer la capture. Le partage reste disponible même si GNOME ouvre l’aperçu. Pour terminer la liaison, choisissez **Ordinateurs → Arrêter le partage** sur l’un des postes. En dernier recours, utilisez le clavier physique de l’Acer et verrouillez sa session.

La grille des applications, Activités, les changements de fenêtre et de bureau ne ferment plus le partage. Le moteur suit les changements de zones d’écran. Un jeu ou une session distante peut retenir le pointeur. Évitez de contrôler le Dell en retour depuis Remmina sur l’Acer. Le verrouillage, la perte de liaison, la modification des droits du poste, la fermeture du portail et la désactivation de l’extension interrompent le partage. Seules les coupures de transport et les transitions d’alimentation distantes décrites ci-dessus déclenchent la reconnexion. Un jeu ou client tiers non reconnu peut retenir le pointeur. Évitez les traversées avec des touches ou boutons enfoncés. Cette fonction vise le bureau et ne remplace pas le mode de capture relative des jeux.

## Architecture et limites vérifiées le 30 décembre 2026

La revue du [client DTLS amont](https://github.com/feschber/lan-mouse/blob/v0.12.0/src/connect.rs) montre que l’émetteur ne vérifie pas le certificat du récepteur. Le [serveur](https://github.com/feschber/lan-mouse/blob/v0.12.0/src/listen.rs) vérifie l’empreinte entrante. Chaque instance est donc isolée du réseau physique par [Bubblewrap](https://github.com/containers/bubblewrap). Elle ne voit que sa boucle locale et utilise une configuration temporaire. Les datagrammes sont encapsulés dans le canal SSH à clé d’hôte vérifiée. Le compagnon surveille l’autorisation et les réponses aux sondes dans les deux sens. Aucun repli en UDP direct. Aucun journal de saisie. Le cache XDG privé distributed-desktops-input est séparé par profil sur les deux postes. Le système peut conserver sa propre décision de permission.

Le Dell a annoncé InputCapture et RemoteDesktop v2. Dans un bus privé avec portail simulé refusant la demande, le binaire officiel a demandé ces deux interfaces. Deux instances avec périphériques synthétiques ont confirmé l’entrée du pointeur. Le test de canal muet a arrêté les deux processus en environ 0,76 seconde. Le test des deux compagnons a réussi 16 fois de suite avec transport SSH simulé, clés temporaires et démons réels. Les tests ne mesurent ni la libération physique des touches ni la latence du réseau réel.

Avant diffusion, vérifier sur les deux machines le dialogue GNOME réel, l’identité SSH, le passage dans les deux sens et la reprise après coupure avec Maj enfoncée. Essayer 50 allers-retours, les coins actifs, les jonctions internes, les échelles différentes, les écrans portrait, la molette, les accents, AltGr et le refus du portail. Lan Mouse propose des barrières par sortie. GNOME peut en refuser certaines. Le maintien exact de la hauteur relative entre écrans n’est pas garanti. Vérifier qu’aucune touche ne reste enfoncée et qu’un refus ne déclenche pas de nouvelle tentative.
