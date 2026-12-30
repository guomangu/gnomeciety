# État de la recette · 0.12.39

## Redémarrage du poste distant · 30 décembre 2026

Le Dell est resté ouvert, RPM 0.12.38. Le journal local indique le retrait du moniteur virtuel à 17 h 00 min 29 s puis la déconnexion d’une socket EIS à 17 h 01 min 42 s. Reprise des sessions et mémorisation de la disposition activées. Un profil de disposition correspond à l’identité de l’Acer, aucune liaison dans restore-displays et profil d’entrée gauche sélectionné conforme à l’identité locale. L’absence de liaison explique l’absence de nouvelle demande d’écran. Ces relevés ne déterminent ni la cause exacte de son effacement ni le code de sortie du canal SSH au moment de la perte des entrées.

Le test de redémarrage reproduit une réponse de l’ancienne session après disparition de l’écran, suivie d’une coupure SSH puis du retour de GNOME verrouillé. La version antérieure oubliait la liaison dès la première réponse identique. Deux réponses espacées de trente secondes sont maintenant nécessaires à partir de la première sonde après douze secondes. Une erreur intermédiaire remet la vérification à zéro. Une nouvelle session valide déclenche une seule demande et la nouvelle sortie confirme la liaison. Une réponse perdue après envoi reste incertaine et bloque une nouvelle ouverture automatique pour cette session.

Côté entrées, le récepteur cesse immédiatement de transférer les événements et distingue la fermeture normale d’un signal tardif de [logind](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html) (interface login1.Manager, consultée le 30 décembre 2026). Une topologie inconnue et un démarrage lent n’équivalent plus à un refus. Les sondes réutilisent la lecture de Mutter en cours. Les tests couvrent le verrouillage pendant la suspension, l’identité modifiée, le profil retiré et l’arrêt volontaire.

Validation sur main avec 544 tests Python, 10 Rust et 9 contrôles complémentaires. Démarrage du Shell privé et trois cycles RDP réussis. Le banc Lan Mouse a confirmé le passage avec le même émetteur après coupure et déverrouillage simulés. RPM extrait, empreinte et simulation de mise à jour vérifiées. Paquet non signé, non installé.

Limites à contrôler lors de la [recette sur les deux postes](docs/ASSISTANT.md#redémarrage-du-seul-poste-distant). Une fermeture propre sans perte SSH ni signal d’alimentation dans les 1,8 seconde demeure un arrêt pour les entrées. Une ancienne session qui répond encore aux deux sondes peut être interprétée comme une fermeture volontaire. L’historique des dispositions ne constitue pas un accord de reconnexion. Réenregistrer l’extension d’écran une fois depuis le menu si la liaison est absente.

## Processeur et démarrage du 30 décembre 2026

Dell, huit processeurs logiques. Ordinateurs 0.12.37 chargé dans Shell, Mutter Fedora 51.2-1.fc45. Après redémarrage le client EIS s’est déconnecté à 16 h 02 min 07 s. La sortie Meta-0 a été ajoutée deux secondes plus tard et retirée à 16 h 15 min 47 s. Cette chronologie est compatible avec la suspension de Lan Mouse pour le bureau étendu. Elle ne démontre ni un refus du portail ni l’état de l’Acer à la première tentative de passage. Trois assertions de position dans la pile des fenêtres à 16 h 12 min 43 s restent distinctes des assertions de zone de travail du précédent banc.

Charge globale lue dans /proc/stat et répartie par différences de cpu.stat des groupes systemd, rapportées à la capacité des huit processeurs. Le premier échantillonnage compte 300 intervalles d’environ une seconde. Il inclut dans le total le temps d’attente des E/S. Le second le déduit. Les résultats sont arrondis.

| Intervalle ou instant local | Total | Mesures associées |
| --- | --- | --- |
| 16 h 10 min 53 s à 16 h 15 min 53 s | 52,1 % en moyenne | Groupe ChatGPT, compilation et essais 32,1 %, Mission Center 7,11 %, Shell 2,43 %, bureau distant 0,99 %, compagnon 0,02 % |
| 16 h 13 min 48 s | 88,1 % | Groupe ChatGPT et travaux 57,24 %, Mission Center 12,18 %, Shell 2,46 %, bureau distant 1,97 %, compagnon 0 % |
| Retrait de Meta-0 | 53,3 % | Shell passe à 15,21 % pendant une seconde, puis redescend |
| 16 h 17 min 41 s à 16 h 18 min 10 s | 9,27 % en moyenne | Après fin de compilation, sans banc graphique ni écran étendu |
| 16 h 18 min 12 s | 80,9 % | Deux groupes Chrome Flatpak démarrés à 16 h 18 min 10 s consomment ensemble 52,8 %, Mission Center 8 %, Shell 4 % |
| 16 h 18 min 41 s | 89,2 % | Paramètres GNOME 48,6 %, Mission Center 8,9 %, Shell 8,4 %, groupe ChatGPT 8,4 % |

La liste des processus systemd confirme que ChatGPT, les outils Codex, cargo et rustc partageaient un groupe. Impossible de leur attribuer individuellement les 57,24 %. Les lancements d’applications, les bancs en rendu logiciel et la compilation contribuent aux fluctuations. Pas de charge soutenue à 99 % imputable à l’extension dans ces relevés. La saturation exacte décrite par l’utilisateur reste non mesurée. Derniers contrôles de livraison limités à un cœur par affinité et à basse priorité. Aucun processus de l’utilisateur arrêté ou bridé.

## Passage des entrées et grille

Le moteur [Lan Mouse 0.12.0](https://github.com/feschber/lan-mouse/blob/v0.12.0/input-capture/src/libei.rs) proposait aussi les jonctions internes des écrans et ne vérifiait pas les identifiants refusés par [InputCapture](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.InputCapture.html). Le correctif calcule les segments extérieurs en pixels logiques, élimine les refus, exige un segment accepté par direction, écoute l’activation avant la requête et débloque les tâches en cas d’échec. Un pair autorisé peut être encore en attente du pointeur. La confirmation provient maintenant de DeviceEntered, avec compatibilité des anciens pairs. Les refus et arrêts volontaires ne sont pas rejoués. Voir [le parcours](docs/PARTAGE_ENTREES.md).

Les deux processus utilisant le nouveau moteur ont signalé ENTERED, y compris après démarrage différé et réveil simulés. Arrêt sur liaison muette en 0,765 s. Portails physiques et véritable réseau Dell–Acer à vérifier. Les réglages d’autorisation ne remplacent pas un test du bord extérieur.

La carte LAN restait superposée à la grille. Le conteneur se masque désormais pendant les transitions, la recherche et la grille. Sur deux sorties privées, V-Shell 125 et cartes activées, les clics sur les points 2, 1 puis 3 ont donné les positions horizontales 1 280, 0 et 2 560. Le témoin sans cartes a également réussi. Cela valide le parcours corrigé sans démontrer que les cartes bloquaient chaque clic sur le Dell.

## ChatGPT et Codex sur le moniteur principal

Le client 26.1218.102019 observé sur le Dell utilisait XWayland, sur le premier bureau du principal DP-6 à 100 %. Au retrait du virtuel, l’écran intégré est passé de 3 840 × 2 400 à 250 % à 1 440 × 900 à 100 %. La taille globale X11 a changé de facteur 3 à 1, sans déplacement nécessaire du client.

Reproduction avec profil vide hors ligne, Shell privé GNOME 51, deux sorties puis une troisième via PipeWire, V-Shell 125, O-Tiling 32, Dash to Panel 74 et Blur my Shell 81. L’ajout seul conserve l’image. Deux essais XWayland reproduisent le contenu réduit en haut à gauche et les zones noires à 250 % sur le secondaire. Le cadre reste à 1 888 × 1 000. Dans la même zone normalisée du cadre, le nombre de pixels de contour passe de 2 757 à 843 et reste à 843 après retrait tant que l’échelle reste élevée. Modifier le cadre d’un pixel laisse le contenu miniature. Sans les extensions supplémentaires le premier essai ne reproduisait pas le défaut. La contribution de chaque extension et l’ombre débordant physiquement sur d’autres écrans restent à isoler.

Avec le lanceur Wayland natif, après chargement, mêmes contours centrés et 2 757 pixels à chaque étape. Il faut quitter entièrement le processus précédent pour changer de moteur graphique. Voir [le lanceur](docs/ASSISTANT.md#codex-sur-un-bureau-à-échelles-différentes). La protection du cadre ne traite que les vraies variations de géométrie. Elle ne peut pas réparer une image incorrecte à l’intérieur d’un cadre stable.

## Vue d’ensemble sur écran secondaire

Références consultées le 30 décembre 2026, [réglages GNOME](https://help.gnome.org/gnome-help/multitasking-workspace-behavior.html) et [V-Shell](https://github.com/G-dH/vertical-workspaces). Contrôle du code installé de V-Shell 125 dans lib/windowManager.js, lib/workspacesView.js et lib/workspaceThumbnail.js. Le Dell utilise les bureaux dynamiques. Pour comparer les mêmes identités, le banc privé fixe deux bureaux et place une fenêtre GTK par couple écran et bureau. Le pointeur est sur le secondaire. Le coin GNOME était désactivé sur le Dell, le défaut se reproduit aussi en ouvrant directement la vue native.

| Configuration | Résultat de la demande du bureau 2 |
| --- | --- |
| Principal uniquement et V-Shell isolé, comme sur le Dell | Les deux fenêtres secondaires sont communes, sans miniatures distinctes. Le bureau 1 reste actif. |
| Tous les écrans et V-Shell isolé | Les deux fenêtres secondaires échangent leur bureau. Le bureau 1 reste actif. |
| Tous les écrans et changement global | Le bureau 2 devient actif. Les vues et miniatures correspondent à Mutter et les quatre fenêtres conservent leurs affectations. |

Le banc `bash tests/overview-lab.sh --repair` exerce les commandes du menu sur les réglages privés avant de créer les fenêtres. La désactivation du survol sans étiquette évite le chemin V-Shell 125 qui appelle ease sur une étiquette inexistante. Cette erreur est indépendante du mode de bascule. Le coin annule une ouverture différée lors d’une transition. Les cartes des pairs mis à jour excluent les fenêtres communes du décompte. Les anciennes versions peuvent encore les compter. Aucune réécriture automatique des préférences lors de la connexion d’un moniteur.

## Contrôles de livraison

530 tests Python, 10 tests Rust et 9 contrôles supplémentaires réussis. Extraction du RPM, commandes, session simulée, empreinte et simulation de mise à jour validées. RPM privé non signé, non installé. Reste à examiner le comportement sur la topologie physique après mise à jour, notamment les bureaux dynamiques et la reprise des entrées sur les deux postes.

## Fermeture du moniteur virtuel · 30 décembre 2026

Le Dell chargeait bien Ordinateurs 0.12.36 et les RPM Mutter 51.2-1.fc45. Pendant le retrait réel à 12 h 44, le journal montre des erreurs d’allocation d’acteurs, de dimensions du viewport et de rétroéclairage. Il ne contient pas la paire d’assertions du banc à cet instant. Des erreurs de V-Shell existent aussi hors retrait. Aucun lien causal établi entre ces messages, les assertions reproduites et une fermeture de session.

### Deux mécanismes distincts

La pile GDB du Shell privé passe par `on_monitors_changed_internal`, `meta_window_update_for_monitors_changed`, `meta_window_move_resize_internal`, `meta_window_wayland_move_resize_internal`, `meta_window_get_work_area_for_logical_monitor` puis `meta_workspace_get_work_area_for_monitor`. Dans les sources 51.2, [Mutter choisit la cible](https://github.com/GNOME/mutter/blob/51.2/src/core/window.c#L4210-L4250) avant de terminer le changement du moniteur courant. [Wayland](https://github.com/GNOME/mutter/blob/51.2/src/wayland/meta-window-wayland.c#L558-L575) demande alors [les limites de la fenêtre](https://github.com/GNOME/mutter/blob/51.2/src/core/window.c#L8211-L8234) à partir de l’ancien objet. Le numéro n’est plus valide. Le [correctif natif](packaging/README.md#mutter-512-sur-fedora-45) vérifie les objets avant tout accès et conserve les assertions de Mutter.

Avec O-Tiling et deux fenêtres GTK sur la sortie retirée, le témoin Fedora donne six assertions sur le numéro et six sur la zone de travail. Même scénario avec la bibliothèque du RPM local chargée dans le Shell privé, zéro pour ces deux signatures. Le contrôle des cartes mémoire confirme la bibliothèque utilisée. Cette comparaison porte sur libmutter et conserve les autres bibliothèques système. L’extension seule ne remplace pas libmutter.

[O-Tiling](https://github.com/oliwebd/o-tiling) 32, version 2.13.00, programme une migration entière quand le nombre de sorties varie, même pour les arbres des sorties conservées. Le banc a enregistré un déplacement tardif environ 4,5 s après le rangement, puis une correction qui masquait le défaut à la lecture des seules positions finales. L’adaptateur 0.12.37 actualise la correspondance par connecteur avant que le gestionnaire ne décide de déplacer ces arbres. Les différences d’ordre des signaux sont testées par simulation. Aucune preuve qu’un seul ordre explique tous les incidents physiques.

### Contrôle des fenêtres et de la barre

[Banc GNOME 51 privé](tests/rdp/README.md) avec écrans locaux simulés, flux PipeWire et vraies fenêtres GTK. L’observation commence après préparation des deux bureaux locaux. Un essai intermédiaire a échoué dès cette préparation, avant création du flux. Le pilote place maintenant la fenêtre secondaire avant de séparer les bureaux et exige leur indépendance avant connexion.

| Configuration | Retrait vide | Retrait de deux fenêtres |
| --- | --- | --- |
| Bureaux fixes | 4 → 4 | 4 → 5 |
| O-Tiling et bureaux dynamiques sur le principal | 3 → 3 | 3 → 4 |
| Deux écrans locaux et un écran ajouté, O-Tiling | 3 → 3 | 3 → 4, bureau actif conservé |

Avec [Dash to Panel 74](https://github.com/home-sweet-gnome/dash-to-panel/blob/master/src/panelSettings.js), l’identifiant d’une nouvelle sortie peut manquer dans les positions enregistrées. La valeur de repli du schéma est BOTTOM. Deux exécutions finales consécutives avec Dash to Panel ont vérifié BOTTOM puis TOP sur la barre réelle du Shell privé, quatre connexions au total, ainsi que la suppression des entrées temporaires. Sur le dernier bureau vide, la fenêtre témoin a reçu 1 248 × 640 sur 1 280 × 672 disponibles. Les scénarios ne reproduisent ni les changements d’échelle de la dalle Dell ni toutes les extensions du compte. Après les contrôles, la désactivation puis la fermeture du Shell jetable produisent encore des diagnostics critiques GLib sur des gestionnaires de signaux absents et GJS sur la destruction d’acteurs pendant le ramasse-miettes. Leur origine exacte reste à isoler. La recette sur les postes physiques reste ouverte.

### Charge du Dell

Échantillons de trois secondes, huit processeurs logiques. Charge globale obtenue par différences de /proc/stat, services via les deltas usage_usec de cpu.stat divisés par la durée et le nombre de processeurs. Pendant la compilation locale de Mutter à sept tâches, 92,2 % occupés dont 87,32 % dans le groupe hébergeant la compilation et l’application, 0,184 % dans GNOME Shell, 0,286 % dans GNOME Remote Desktop et moins de 0,01 % dans distributed-desktops.service. Après compilation, charge globale de 3,1 % et groupe de compilation à 0,55 %. Le groupe contient plusieurs processus. Ces mesures n’isolent pas une extension au sein de Shell et ne capturent pas exactement l’instant du 99 % signalé. Aucun motif mesuré pour réduire la cadence de capture en jeu. Préférer deux tâches de compilation en basse priorité.

### Distribution

521 tests Python, 10 Rust, 9 contrôles d’emballage, session privée, démarrage des entrées et de Waypipe, trois transitions EIS avec PipeWire. RPM Ordinateurs 0.12.37 et paire de RPM Mutter privés non signés, empreintes contrôlées et transaction combinée simulée sur copie de la base RPM sans exécuter les scripts. Aucun déploiement. Reprendre avec une session de test sur le Dell, vérifier les versions chargées, les échelles 100 % et 250 %, deux connexions Acer, les bureaux et les journaux de rendu.

## Reprise par ordinateur au 30 décembre 2026

Sur main, 512 tests Python, 10 Rust, 9 contrôles d’emballage et `make package check-session` réussis. RPM privé non signé, extraction, empreinte et transaction de mise à niveau vérifiées sur une copie de la base RPM, sans scripts ni contrôle de place. Version installée sur le Dell au contrôle, 0.12.34.

- [Banc Waypipe](tests/waypipe_startup.sh) sous GNOME Shell 51 isolé avec bus et SQLite réels. Trois pairs simulés sur cinq, pause pendant le retour des autres, puis cinq ouvertures uniques. Le test remplace le transport SSH et le lancement effectif.
- [Banc RDP](tests/rdp/README.md) avec Mutter, PipeWire et libei. Une demande manuelle et deux reprises réussies dans le même Shell. Les deux dernières reconstruisent le contrôleur à partir du réglage enregistré. Le client et le réseau sont simulés. Les dispositions partielles et l’ordre de retour sont vérifiés sur variants dans [test_display_resume.py](tests/test_display_resume.py).
- Placement GTK, profil de réception sélectionné et reprise depuis une direction récente validés en sessions jetables. La grille et Activités conservent le processus de partage.
- Les demandes de disposition physique suspendent aussi la capture avant écriture. Un délai expiré ou un numéro de configuration modifié annule cette écriture. La méthode de contrôle et l’application temporaire suivent [DisplayConfig de Mutter 51.2](https://github.com/GNOME/mutter/blob/51.2/data/dbus-interfaces/org.gnome.Mutter.DisplayConfig.xml). Les préférences du Shell utilisent [GSettings](https://docs.gtk.org/gio/class.Settings.html). Références consultées le 30 décembre 2026.

La [recette matérielle](docs/ASSISTANT.md#reprise-multi-postes) reste à effectuer sur des sessions sauvegardées après mise à jour des postes. Vérifier le retour après arrêt de chaque machine, Remmina, la capacité multi-client du serveur réel et la capture dans Borderlands 2. Une session indisponible au moment d’une fermeture normale peut entraîner une reprise ultérieure. Oublier explicitement une ligne pour lever le doute.

## Incident EIS et correction du 30 décembre 2026

Le Dell en 0.12.32 a ajouté Meta-0 à 06:29:29,563. À 06:29:30,157, le portail GNOME a refusé la barrière 4 qui recoupait une zone de moniteur. Deux échecs d’ajout de périphériques et une reprise avant DEVICE_READY ont précédé l’assertion dans eis_seat_destroy à 06:29:30,160. Le rapport de GNOME Shell 27374 montre SIGABRT dans libeis 1.6.0 via meta_eis_source_dispatch de Mutter 51.2. Le démarrage automatique était configuré. Les traces ne nomment pas le client de capture fautif.

[Mutter 51.2](https://github.com/GNOME/mutter/blob/51.2/src/backends/meta-input-capture-session.c) désactive la capture quand les moniteurs changent. Le [portail InputCapture](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.InputCapture.html) impose des barrières sur les bords extérieurs. [Lan Mouse 0.12.0](https://github.com/feschber/lan-mouse/blob/v0.12.0/input-capture/src/libei.rs) reconstruit la session après changement de zones et propose une barrière par zone pour la direction choisie. Une jonction entre deux écrans ne convient plus à cette barrière. La concomitance explique la stratégie retenue sans établir à elle seule la cause interne du défaut libeis.

La 0.12.34 retire le filtrage des journaux et sépare les sessions d’entrée avant la demande RDP. Le [banc GNOME](tests/rdp/README.md) a réalisé trois cycles sur le même Shell avec attente de fin du processus, contrôle D-Bus, ajout et retrait de Meta-1 en 1366 × 768 puis reprise. 487 tests Python et 10 tests Rust réussis. La liaison SSH, le vrai client Remmina et la disposition physique restent à vérifier. La modification concerne les demandes initiées depuis le menu. Les clients externes et les séquences entièrement lancées hors du Shell ne bénéficient pas de la même coordination.

## Capture de jeu en 0.12.33

Le 30 décembre 2026, 484 tests Python, 10 Rust, 9 contrôles d’emballage et make package check-session réussis sur main. Le [banc KWin](tests/kwin/README.md) obtient dix déplacements relatifs 5 × 3 dans SDL via Waypipe et Xwayland Satellite. Le banc pointer-lab.py vérifie le remplacement d’une sous-surface et deux libérations avec Super. Le Dell utilise encore 0.12.32. Acer joignable avec raccourci détecté. Rotation, vitesse et recapture à valider en partie. RPM privé non signé, empreinte, extraction et dépendances contrôlées sur copie RPM sans installation ni contrôle de place par RPM.

## Contrôles antérieurs

La 0.12.32 rétablit le partage après une perte SSH ou un signal de veille distant. Deux moteurs Lan Mouse isolés ont retrouvé le pointeur avec le même émetteur après une rupture du transport, puis dans un scénario de veille suivi d’un verrouillage et d’un déverrouillage. L’arrêt volontaire du récepteur a terminé le partage. SSH, alimentation et périphériques simulés. Vérifier une vraie veille et un redémarrage sur [les deux postes](docs/PARTAGE_ENTREES.md).

Validation sur main avec 475 tests Python et 10 tests Rust réussis, bus privé et GNOME imbriqué. DNF hors ligne sur copies temporaires de la base RPM, scripts désactivés, a accepté l’installation et la mise à jour depuis 0.12.31. Il a refusé les deux installations sans fournisseur de `remmina` ou de `remmina-plugins-rdp`. Empreinte et intégrité du RPM vérifiées.

La 0.12.31 attend le poste distant même quand SSH répond avant GNOME. Dans le laboratoire, un même processus émetteur a traversé une absence de route, un pont indisponible puis une session verrouillée et a atteint ENTERED sans lancement manuel du récepteur. Moteurs Lan Mouse réels, périphériques, SSH et état de session simulés. À confirmer sur les deux ordinateurs après un démarrage décalé.

La 0.12.30 permet de sélectionner une direction connue sans relancer une connexion. Sous GNOME isolé, une action cliquable sur profil récent a enregistré la direction gauche sans lancer de partage. La réactivation de l’extension a lancé cette direction avec un compagnon factice. Vérifier la reprise physique après reconnexion des deux postes.

La 0.12.29 conserve la liaison dans Activités et la grille des applications. Régression reproduite en 0.12.28 dans GNOME isolé avec compagnon factice. Les demandes de restauration utilisent les portails du poste dès le premier partage. Vérifier encore sur les deux machines la délivrance effective des jetons, le retour du pointeur après un changement d’écran et le démarrage sans interaction après reconnexion.

La 0.12.28 regroupe les commandes sous un seul menu par ordinateur. Les bureaux LAN autorisés sont lus automatiquement. Vérifier sur les deux postes **Acer → Bureaux**, le retour après confirmation et l’absence de doublons après reconnexion.

La 0.12.27 retire le menu de réception vide. Un poste déjà associé avec accès complet peut demander la réception depuis son menu de partage. Pont GJS testé sur bus privé, moteurs Lan Mouse réels avec périphériques simulés et transport SSH simulé. Le dialogue des portails et le franchissement physique restent à vérifier.

Version privée 0.12.26 · La commande de partage ouvre directement le plan GTK. Test sous GNOME 51 isolé avec deux moniteurs virtuels et changement de côté. Le compagnon utilise en priorité la copie privée de Lan Mouse livrée dans le RPM. La liaison physique reste à valider.

La 0.12.25 ajoute des profils de clavier et souris dans Options. Test de démarrage sur GNOME 51 isolé avec compagnon factice et aperçu initial, puis démarrage décalé des deux compagnons avec moteurs réels et saisie simulée. Aucun test d’autorisation réelle sur l’Acer. Voir [les limites de la reprise](docs/PARTAGE_ENTREES.md#enregistrer-et-démarrer-automatiquement).

La 0.12.24 unifie la distribution DNF. Installation neuve, mise à jour du RPM complet et remplacement du compagnon 0.12.23 testés sous DNF5 dans trois racines temporaires avec une copie de la base RPM, sans dépôts, scripts ni déclencheurs système. Chaque cas laisse un seul paquet avec extension et service. Aucun changement de la session réelle.

Le partage clavier et souris sans vidéo a passé les essais avec Lan Mouse 0.12.0 et des périphériques simulés. La recette physique sur le Dell et l’Acer reste ouverte. [Procédure et limites](docs/PARTAGE_ENTREES.md).

## Recette antérieure 0.12.22

Le parcours de partage a affiché une mire de 640 × 480 via un serveur PipeWire privé, un portail D-Bus simulé et Waypipe local, directement puis dans KWin. Remmina 1.4.44 a ouvert la fiche RDP fictive sans connexion. Aucun essai de connexion RDP réelle, de sélection dans le portail de l’Acer ni de reprise sur Steam distant. [Procédure de recette](docs/ASSISTANT.md#fenêtre-déjà-ouverte-sur-le-poste-distant).

**Mise à jour 0.12.21 expérimentale** · [Audit, résultats et limites](docs/AUDIT_PRODUCTION.md). Les résultats ci-dessous concernent la version précédente.

## Recette antérieure 0.12.20

**Prototype expérimental.** Connexion réelle, catalogue et lecture des bureaux confirmés en 0.4.0 par les essais utilisateur. Base locale Ultramarine 45, GNOME Shell 51.2, GJS 1.90.2, Python 3.15.3, PyGObject 3.58.1, Waypipe 0.11.2, OpenSSH 10.6p1, Xwayland-Satellite 0.8.3, Remmina 1.4.44, Moonlight Flatpak 6.2.0. Sunshine absent du PATH local. Acer sous GNOME Shell 51.2 avec compagnon 0.12.8 détecté.

[Deux modes de lancement](docs/ASSISTANT.md#bureau-isolé-par-application) dans le catalogue. Vérifier la nouvelle interface sur les deux postes et les lanceurs tiers susceptibles de réactiver MangoHud.

## Preuves reproductibles

- Sur deux serveurs Xwayland en sessions GNOME jetables, avec mode Wayland simulé à 1920 × 1080 et identité du jeu simulée, le contrôleur a préservé la fenêtre de 4800 × 2700 quand la racine X11 avait cette taille. Avec une racine de 1920 × 1080, il a réduit le cadre à cette définition et préservé l’enfant décalé de 240 pixels. Une fois l’enfant replacé en (0, 0) à 4800 × 2700, il l’a réduit à 1920 × 1080. Rejouer les simulations avec `PYTHONPATH=tests python3 -m unittest test_game_geometry`.

- `make package` compile les sources Python, GSettings et gettext, contrôle la syntaxe JS et le lanceur, exécute 406 tests Python, 6 tests de distribution et 9 tests Rust et le scénario d’installation avant génération du RPM et du ZIP. PyGObject avertit de dépréciations asyncio sur Python 3.15, à revoir avant 3.16.
- `./distributed-desktops demo` simule Dell et Acer avec passage de w1 à w2. `./distributed-desktops doctor --json` sonde localement. `waypipe --help` confirme --xwls.
- [Essais GNOME isolés et lancement Waypipe sur Acer](docs/AUDIT_UX.md). Plein écran isolé validé sur le Dell 0.12.10, capture au clic depuis la 0.12.13, rotation et transfert inter-écrans à vérifier en partie.
- `(cd dist && sha256sum -c SHA256SUMS)`, `rpm -K --nosignature dist/*0.12.20*.rpm` et contrôle ZIP pour l’intégrité locale. RPM privé non signé. Aller-retour réel confirmé en CLI.

| Recette | Niveau et suite |
|---|---|
| T01 | 20 cycles ACTIVE puis INACTIVE réussis en session GNOME 51.2 jetable. |
| T02 | Recherche et reprise simulées. Vérifier l’hôte éteint et le temps de réponse. |
| T03 | Adaptateurs fixes. Vérifier les libellés hostiles dans le Shell. |
| T04 | Réservation interrompue et consommateur unique simulés. |
| T05–T07 | Non exécutés. Tester collision X11, GPU, trois écrans et échelle avec accord. |
| T08 | Révision périmée refusée en simulation. Tester déplacement réel. |
| T09 | Deux changements réels en CLI. Tester trois cartes dans le menu, un seul client actif et le retour Dell accessible. |
| T10–T11 | Refus de source ambiguë simulé. Surveillance et suspension des flux externes indisponibles. |
| T12 | Clé modifiée, expiration et révocation simulées. |
| T13–T15 | Route incorrecte refusée et hôtes séparés en simulation. Tester coupure physique, noms identiques et VPN. |
| T16 | Non exécuté. Tester LAN puis WAN distinct, jeu, son, manette et pertes. |
| T17 | Installation, seconde installation et retrait en HOME temporaire, profil Remmina témoin préservé. |
| T18 | Non exécuté. Refaire l’inventaire au retour de veille. |

Mesurer sur les postes 30 actions et 30 minutes par mode selon §13 du cahier. Les objectifs de latence, de charge et d’images par seconde ne sont pas mesurés. Les favoris, la gestion avancée des fenêtres et sources, la supervision des processus détachés et le portage Rust restent ouverts.

Références consultées le 28 décembre 2026, pages vivantes sans révision figée : [GNOME SearchProvider2](https://developer.gnome.org/documentation/tutorials/search-provider.html), [OpenSSH](https://man.openbsd.org/ssh), [sshd](https://man.openbsd.org/sshd), [Sunshine](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) et [Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide).

## Contrôle physique et pont GNOME

Les résultats locaux build/connexion-reelle.json et build/applications-acer.json attestent une réponse LAN réelle, les droits catalog.list et workspaces.list et la découverte de la calculatrice. Le statut unknown initial précède les lectures du service. Une négociation réussie ne prouve pas la disponibilité de chaque fonction.

Après réouverture de la session graphique Acer, build/test-bureaux-acer.log contient une liste réelle de révision 1. Le bureau 1 est actif avec deux fenêtres, le bureau 2 inactif et vide. L’objet du pont répond. Ne pas conserver ni réutiliser les identifiants de ce relevé. La lecture locale du profil Dell indique read vrai et activate faux. Aucun droit réel modifié.

## Bascule sur le LAN Dell–Acer

Le rapport local `build/aller-retour-acer-i3xc9gw7.json` confirme trois
bureaux sur l’Acer. Le Dell 0.5.3 a demandé puis observé les passages
1 → 2 et 2 → 1. Les deux étapes valent VERIFIED. La sortie associée de
`check-host acer --connect` indique un pair 0.5.2, sans simulation, avec
les trois droits effectifs. Le contrôle du RPM Dell 0.5.3 a réussi.
Ce résultat valide le [parcours CLI](recette/README.md).

## Menu et appairage

Le RPM 0.5.4 du Dell a été vérifié avant compilation. L’utilisateur confirme
le fonctionnement du parcours de retour. Le scénario T09 complet avec client
de diffusion reste distinct.

En 0.6.0, les essais isolés couvrent la migration de l’ancien appairage,
le dépôt d’une invitation via le pair exécuté en processus séparé, les refus
et la révocation. Les tests Gio et GJS couvrent la recherche, le choix du
bureau, les deux identités SSH simulées et le déplacement de fenêtres
fictives. Le test de consommation d’un ticket intercepte le lancement graphique.

Le bac à sable empêche la création du socket D-Bus privé et ne donne pas
accès à la session graphique. Le chargement des modules GJS fonctionne,
mais make check-ui et make check-session restent à exécuter sur le Dell.
Le [guide des deux postes](docs/ASSISTANT.md) décrit le contrôle réel
des invitations, du transfert graphique et de l’association. Les README
des modules, les index et le contrat D-Bus ont été revus.

## Redémarrage et mode hybride 0.6.1

Au démarrage observé sur le Dell 0.6.0, NetworkManager a activé la liaison
directe et le service utilisateur a démarré. Quatre erreurs GNOME Shell
concernent un NavigationItem déjà détruit. Le traitement différé du clic
est testé avec GLib. L’import après reconnexion, les réponses tardives et
la séparation du diagnostic Waypipe sont couverts hors ligne.

Le réseau du bac à sable refuse Netlink. Le diagnostic local s’arrête avant
le contact SSH. La cause précise de l’indisponibilité distante et la restauration
sur matériel restent à confirmer. Aucun changement de clés ni de droits.
Les préférences, le schéma et les modules se chargent hors écran. Reprendre
par le commutateur du Dell selon le [guide](docs/ASSISTANT.md). README des
modules modifiés, schéma, traductions et index relus.

## Validation 0.10.0

Dell 0.9.0 observé le 28 décembre 2026. Les configurations enregistrées indiquent environ 60 Hz. Liaison 1 000 Mbit/s, compteurs sans erreur ni abandon relevé. Mesure de deux secondes sans partie confirmée, 0,23 Mbit/s reçus et 0,05 émis. Le cumul depuis la remise à zéro ne permet aucune attribution par processus. Le serveur RDP utilisateur a négocié H.264 et initialisé VA-API Intel. Le service système gnome-remote-desktop-configuration.service accumule des délais d’attente. Bus système bloqué dans l’environnement de test. Cause à diagnostiquer sur le poste.

Waypipe 0.11.2 local annonce video: true. Paramètres Gio vérifiés sur le staging avec le backend mémoire. Mesure Ethernet vérifiée sur le câble. Tests du débit cible, du limiteur et du consentement sur données isolées. Pas de mesure de rendu ni de test sur l’Acer. Reprendre avec [la recette de jeu](docs/ASSISTANT.md#jouer-sur-le-câble-ethernet), confirmer les temps de trame et le rappel du profil RDP après reconnexion.

## Validation 0.11.0

Le Dell en 0.10.0 a signalé deux échecs d’authentification NLA. La cause du changement des identifiants reste à établir. En 0.11.0, `make package` passe avec 213 tests Python, 5 tests complémentaires et 9 tests Rust. Vérifications du RPM extrait, des sommes SHA256, du ZIP et des traductions réussies. Le RPM est privé et non signé.

`make check-ui` demande un affichage GNOME et `make check-session` ne peut créer le socket D-Bus dans le bac à sable. Aucune lecture d’identifiants réels, connexion ou modification de moniteur durant la recette. Reprendre les parcours dans [l’audit](docs/AUDIT_UX.md) sur les deux postes équipés de la même version.

## Validation 0.11.1

Le saut au survol a été reproduit dans le scénario GJS sur une ligne partiellement visible. Le test distingue désormais le focus passif du clavier. GNOME Shell 51.2 active la fenêtre et ferme Activités dans Main.activateWindow. Le passage en plein écran utilise [Meta.Window.make_fullscreen](https://mutter.gnome.org/meta/method.Window.make_fullscreen.html), vérifié sur les types Mutter installés le 28 décembre 2026.

`make package` passe avec 216 tests Python, 5 complémentaires et 9 Rust. Sommes, archive RPM extraite et ZIP contrôlés. Vérification physique du pointeur, d’Activités et de Remmina en attente selon docs/AUDIT_UX.md.

## Validation 0.12.0

Le fond résiduel a disparu spontanément avant l’installation. Le journal du Dell sous 0.11.1 signale une erreur de texture dans la préparation d’une animation de redimensionnement GNOME. Aucun lien causal établi avec Steam.

Le 28 décembre 2026, vérification des signaux Shell et Mutter 51 installés et des contrats [get_pid](https://mutter.gnome.org/meta/method.Window.get_pid.html), [get_work_area_for_monitor](https://mutter.gnome.org/meta/method.Window.get_work_area_for_monitor.html) et [move_resize_frame](https://mutter.gnome.org/meta/method.Window.move_resize_frame.html). Les 228 tests Python, 5 contrôles complémentaires et 9 tests Rust de make package passent. RPM extrait, ZIP et sommes vérifiés. Les tests sur fenêtres simulées couvrent le glissement, les écrans décalés, la restauration, les fenêtres exclues et les réponses tardives. La session graphique manque à check-ui et la création du socket D-Bus de check-session est interdite. Reprendre sur le Dell selon docs/AUDIT_UX.md.

## Validation 0.12.1

Le 28 décembre 2026, contrôle des ressources installées de GNOME Shell 51.2 et de l’UUID d’O-Tiling 2.13.00 (32). Le [gestionnaire des extensions GNOME](https://github.com/GNOME/gnome-shell/blob/main/js/ui/extensionSystem.js) annonce les transitions. La délégation commence avant l’observation initiale des fenêtres et prend fin après désactivation. Le clignotement s’était arrêté avant la livraison. La fermeture de Steam seule n’avait pas suffi et la disposition avait changé. Le conflit de placement reste une hypothèse.

232 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. Vérification des traductions, de l’archive RPM extraite, du ZIP et des sommes SHA256. Le bac à sable empêche la recette visuelle et le bus de test. Voir docs/AUDIT_UX.md.

## Validation 0.12.2

Le 29 décembre 2026, Dell XPS 13 sous GNOME Shell 51.2. Le RPM et la commande système exposaient 0.12.0. Aucune copie utilisateur détectée. Le RPM 0.12.1 était dans dist, le module tiling.js absent du Shell installé. La délégation n’était donc pas disponible. Les journaux montrent deux demandes Waypipe en H.264 et des avertissements d’allocation, sans preuve d’un lancement du jeu. Le module Layout de V-Shell a signalé un conflit potentiel. Les réglages du coin actif GNOME et du forçage Dash to Panel étaient actifs. Le moniteur externe est le principal dans la disposition enregistrée. La cause du défaut du coin reste incertaine. Références consultées pour le [coin natif](https://github.com/GNOME/gnome-shell/blob/main/js/ui/layout.js) et [Dash to Panel](https://github.com/home-sweet-gnome/dash-to-panel/blob/master/src/panelManager.js).

243 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. Traductions, archive RPM extraite, sommes et ZIP contrôlés. Le bac à sable bloque le bus, l’affichage, le transport vers l’Acer et les droits d’installation. Contrôler le champ runtime, le raccourci du jeu sur l’Acer et le survol physique selon docs/ASSISTANT.md.

## Validation 0.12.3

Le 29 décembre 2026, les rapports locaux bridge-0122 et waypipe-0122 indiquent la délégation à O-Tiling, le raccourci reconnu et Steam actif, sans preuve de fenêtre visible. Le parcours normal refusait une instance déjà active. Relance confirmée couverte hors ligne. Les commandes manuelles utilisent les actions [Meta.Window de Mutter](https://mutter.gnome.org/meta/method.Window.maximize.html) sur la fenêtre active.

250 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. Traductions, RPM extrait, ZIP et sommes vérifiés. Le bus privé et l’affichage sont bloqués dans le bac à sable. Vérifier en session réelle le lancement depuis le catalogue et les boutons natifs avec une fenêtre flottante puis en mosaïque selon docs/ASSISTANT.md.

## Validation 0.12.4

Dell, 29 décembre 2026, RPM installé 0.12.3. Meta-0 ajouté à 00 h 32, Waypipe 60 i/s H.264 à 00 h 34 puis quatre assertions stack_position de Mutter à 00 h 35. Fenêtre concernée inconnue. O-Tiling 2.13.00 peut réappliquer la mosaïque à la restauration. Aucun réglage modifié. Les arguments de [fenêtrage Unreal](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-commandline-arguments-reference?lang=en-US) sont une demande dont la prise en charge par ce port reste à confirmer. API [Meta.Window](https://mutter.gnome.org/meta/method.Window.activate.html) vérifiée avec la typelib 51 installée.

253 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. RPM extrait, ZIP, traductions et sommes vérifiés. check-session bloqué à la création du socket privé, check-ui sans affichage. Reprendre les essais de docs/ASSISTANT.md sur les deux machines, avec diagnostic pendant le jeu.

## Validation 0.12.5

Le 29 décembre 2026, bridge-0124 confirme O-Tiling actif et la délégation. waypipe-0124 confirme SSH et Steam, sans nom de jeu reconnu. La distinction entre le lanceur et le jeu est motivée par les [retours Proton pour 49520](https://github.com/ValveSoftware/Proton/issues/2791). Le mode de compatibilité de l’Acer reste inconnu. Le format du journal de suivi peut varier et la détection reste indicative.

260 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. Traductions, RPM extrait, sommes et ZIP validés. Session privée interdite et affichage inaccessible. Comparer le diagnostic pendant le défaut puis après l’essai sans le wrapper, selon docs/ASSISTANT.md.

## Validation 0.12.6

Le 29 décembre 2026, le Dell en 0.12.4 a une configuration enregistrée avec DP-6 en 1920 × 1080 et Meta-0 en 1366 × 768 à (1920, 312). La capture à échelle 2,5 montre les boutons au-dessus de Meta-0. Reproduction en pixels logiques avec une zone utile simulée commençant à y=344. Le cadre (1486, 216, 1246, 788) devient (1920, 344, 1246, 736). Les limites réelles sont relues à chaque correction. API [fin du déplacement](https://mutter.gnome.org/meta/signal.Display.grab-op-end.html) et [cadre Mutter](https://mutter.gnome.org/meta/method.Window.move_resize_frame.html) contrôlées avec la typelib 51 locale.

266 tests Python, 5 contrôles complémentaires et 9 tests Rust réussis. Traductions, contenu RPM, ZIP et sommes vérifiés. check-session bloqué par la création du socket et check-ui sans accès graphique. Tester le parcours du bureau étendu dans docs/ASSISTANT.md sur Dell après installation. Le problème des clics quand la barre est déjà visible reste à distinguer du défaut de placement.
