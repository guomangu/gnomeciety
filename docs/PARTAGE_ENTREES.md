# Clavier et souris entre le Dell et l’Acer · 0.12.30

Le Dell garde ses périphériques. Sur l’Acer, regardez directement la dalle physique et laissez le bureau local visible. Le clavier suit le pointeur. Aucun écran, son, fichier, presse-papiers ou fenêtre ne transite par ce partage. La session de l’Acer reste indépendante. Le partage donne le contrôle de **toute la session ouverte** à l’autre utilisateur, y compris la possibilité de lancer des programmes.

## Préparer les deux postes

1. Utilisez GNOME 51 Wayland et le [même RPM 0.12.30](../README.fr.md#installation-avec-dnf) sur les deux ordinateurs, puis rouvrez les sessions.
2. Vérifiez que le Dell utilise la route LAN directe et que l’Acer lui a déjà accordé le lancement d’applications avec les clés de contrôle et Waypipe de l’appairage Ordinateurs. Un simple accès au catalogue ou une clé SSH générique ne suffit pas. Cette vérification ne lance aucune application Waypipe.
3. Le RPM x86_64 inclut [Lan Mouse 0.12.0](https://github.com/feschber/lan-mouse/releases/tag/v0.12.0) dans le dossier privé du compagnon. Bubblewrap est requis par DNF. N’ouvrez pas le port UDP 4242 et ne démarrez pas Lan Mouse séparément. La commande `which lan-mouse` peut ne rien afficher. Pour vérifier la copie intégrée, utilisez `/usr/libexec/distributed-desktops/lan-mouse -V`. Le ZIP seul ne fournit pas le moteur.

## Démarrer

1. Sur l’Acer, minimisez Remmina ou changez de bureau pour ne pas renvoyer la saisie vers le Dell. Fermez les autres clients de contrôle distant. Gardez un clavier physique de secours accessible.
2. Laissez l’extension active et la session de l’Acer déverrouillée. La réception démarre à la demande et affiche le nom du poste associé. Aucune action dans le menu de l’Acer n’est nécessaire.
3. Sur le Dell, choisissez **Ordinateurs → Acer → Partager clavier et souris**. La fenêtre **Placer le poste distant** montre en bleu la disposition locale. Faites glisser la tuile verte du côté où vous voyez l’Acer ou utilisez les boutons Gauche, Droite, Haut et Bas. Cliquez sur **Démarrer le partage**. Fermer la fenêtre annule le choix. Le plan représente la direction du passage, sans créer de moniteur Mutter. La taille de la tuile est symbolique. Le choix porte sur le bord du bureau entier. Il ne délimite pas un segment particulier d’un écran.
4. Si GNOME demande une autorisation, vérifiez-la sur le poste concerné. Lan Mouse demande la capture aussi sur l’Acer pour gérer le bord de retour. Il peut inclure le tactile dans la demande de capture. Les périphériques demandés pour l’émulation sont le clavier et le pointeur. Aucune image n’est demandée. Annulez en cas de demande inattendue. Après 90 secondes de préparation inachevée, recommencez depuis le Dell.
5. Attendez **Partage prêt** sur les deux postes. Cette indication confirme l’activation du moteur. Vérifiez ensuite le franchissement dans deux éditeurs vides. Franchissez le bord inverse pour revenir. Le clavier dans la barre supérieure signale une session, y compris l’attente. Il ne garantit pas la position du curseur.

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

**Si les machines démarrent dans un ordre différent**, l’Acer en reprise automatique reste en attente du Dell. Le Dell retente les échecs réseau transitoires et l’indisponibilité du pont GNOME distant après 2, 4, 8, 16 puis 30 secondes au maximum entre les essais. Le bouton d’arrêt interrompt aussi cette attente. Une session verrouillée ou un refus explicite arrête les essais. Les essais cessent dès qu’une liaison est acceptée. Un refus du portail ou une coupure après activation ne déclenche pas de nouvelle prise de contrôle. Pour une reprise immédiate, relancez depuis le Dell. Un arrêt ponctuel conserve le choix pour le prochain démarrage.

**Si l’identité a changé**, vérifiez la clé de contrôle et l’adresse autorisée sur le récepteur, puis le profil réseau et les clés SSH connues sur l’émetteur. Refaire une session manuelle et enregistrer à nouveau le profil seulement après vérification. L’enregistrement côté Dell exige une entrée locale dans ~/.ssh/known_hosts. Ne désactivez pas le contrôle de la clé d’hôte.

## Reprendre le contrôle

Sur le Dell, pressez ensemble **Ctrl gauche + Alt gauche + Maj gauche + Super gauche** pour libérer la capture. Le partage reste disponible même si GNOME ouvre l’aperçu. Pour terminer la liaison, choisissez **Ordinateurs → Arrêter le partage** sur l’un des postes. En dernier recours, utilisez le clavier physique de l’Acer et verrouillez sa session.

La grille des applications, Activités, les changements de fenêtre et de bureau ne ferment plus le partage. Le moteur suit les changements de zones d’écran. Un jeu ou une session distante peut retenir le pointeur. Évitez de contrôler le Dell en retour depuis Remmina sur l’Acer. Le verrouillage, la perte de liaison, la modification des droits du poste, la fermeture du portail et la désactivation de l’extension interrompent le partage. Le partage interrompu reste arrêté jusqu’à une nouvelle commande ou au prochain démarrage configuré. Un jeu ou client tiers non reconnu peut retenir le pointeur. Évitez les traversées avec des touches ou boutons enfoncés. Cette fonction vise le bureau et ne remplace pas le mode de capture relative des jeux.

## Architecture et limites vérifiées le 30 décembre 2026

La revue du [client DTLS amont](https://github.com/feschber/lan-mouse/blob/v0.12.0/src/connect.rs) montre que l’émetteur ne vérifie pas le certificat du récepteur. Le [serveur](https://github.com/feschber/lan-mouse/blob/v0.12.0/src/listen.rs) vérifie l’empreinte entrante. Chaque instance est donc isolée du réseau physique par [Bubblewrap](https://github.com/containers/bubblewrap). Elle ne voit que sa boucle locale et utilise une configuration temporaire. Les datagrammes sont encapsulés dans le canal SSH à clé d’hôte vérifiée. Le compagnon surveille l’autorisation et les réponses aux sondes dans les deux sens. Aucun repli en UDP direct. Aucun journal de saisie. Le cache XDG privé distributed-desktops-input est séparé par profil sur les deux postes. Le système peut conserver sa propre décision de permission.

Le Dell a annoncé InputCapture et RemoteDesktop v2. Dans un bus privé avec portail simulé refusant la demande, le binaire officiel a demandé ces deux interfaces. Deux instances avec périphériques synthétiques ont confirmé l’entrée du pointeur. Le test de canal muet a arrêté les deux processus en environ 0,76 seconde. Le test des deux compagnons a réussi 16 fois de suite avec transport SSH simulé, clés temporaires et démons réels. Les tests ne mesurent ni la libération physique des touches ni la latence du réseau réel.

Avant diffusion, vérifier sur les deux machines le dialogue GNOME réel, l’identité SSH, le passage dans les deux sens et la reprise après coupure avec Maj enfoncée. Essayer 50 allers-retours, les coins actifs, les jonctions internes, les échelles différentes, les écrans portrait, la molette, les accents, AltGr et le refus du portail. Lan Mouse propose des barrières par sortie. GNOME peut en refuser certaines. Le maintien exact de la hauteur relative entre écrans n’est pas garanti. Vérifier qu’aucune touche ne reste enfoncée et qu’un refus ne déclenche pas de nouvelle tentative.
