# Audit des parcours GNOME · 0.12.20

## Confinement pendant les transitions du 30 décembre 2026

Même banc GNOME 51.2 et même parcours à trois sorties que ci-dessous, suivis du cycle de retour manuel au plein écran. Le client GTK et le second bureau sont contrôlés toutes les 50 ms. Sur 205 relevés avant désactivation, la version précédente n’avait plus de découpe Clutter dans 69 cas, dont 40 en plein écran et 29 pendant la transition. Avec la nouvelle version, les 205 relevés montrent une découpe, dont 31 pendant la transition. Les deux découpes ont disparu à la désactivation.

Un second essai a imposé au client GTK une taille minimale de 4800 × 2700. Sur la dalle virtuelle à 250 %, le cadre et le tampon ont effectivement atteint cette taille en plein écran, avec une découpe locale de 1536 × 960. La simulation GJS maintient également une fenêtre géante immobile sur une sortie 1920 × 1080. Ces contrôles mesurent les rectangles de rendu à intervalles réguliers. Ils ne confirment pas l’absence de toute fuite entre deux relevés, ni le cadrage du contenu fourni par le jeu.

Placement initial testé séparément avec identification du jeu simulée. GNOME a signalé le premier affichage en plein écran sur la sortie 0. Une seule demande d’identification a déclenché le passage sur la sortie principale 1 (1920 × 1080). Après un déplacement volontaire vers la sortie 0 (1366 × 768), le client y est resté en plein écran jusqu’à la fin du test.

## Contrôles 0.12.19 du 30 décembre 2026

Banc GNOME Shell 51.2 sans écran physique, profil temporaire, animations désactivées, bureaux communs à toutes les sorties. Le module `IsolatedScale` a piloté deux fenêtres GTK Wayland de test avec attestation simulée. La première a suivi le parcours A → B → A → C → B → C → A. A et B mesurent 1366 × 768 et 1920 × 1080 à 100 %. C mesure 3840 × 2400 à 250 %, soit 1536 × 960 en coordonnées logiques. Chaque transfert a produit un seul cycle de plein écran avec un cadre final aux dimensions logiques attendues. Sur 45 relevés, la seconde fenêtre est restée en plein écran sur A dans son propre bureau, sans prendre le focus ni apparaître sur tous les bureaux.

Nouvel essai avec `IsolatedBounds` et `IsolatedScale` actifs ensemble. Les sept relevés stabilisés du rectangle de découpe Clutter ont tous donné une origine locale (0, 0) et les dimensions logiques exactes de la sortie. La deuxième fenêtre a conservé sa propre découpe. L’appel à `IsolatedBounds.destroy()` a retiré les deux découpes. Ce contrôle mesure la zone de rendu, sans évaluer visuellement les bordures du jeu sur le matériel réel.

Sur A, la rotation en portrait puis le retour en paysage ont produit deux cycles. Le client GTK a reçu 768 × 1366 puis 1366 × 768. Ces mesures ne valident ni les pixels produits par un jeu dans KWin ni le transport distant. La hausse de définition de la surface enfant X11 et le retour à la taille initiale sont couverts par simulation dans `test_game_geometry.py`.

### Limite observée sur les postes avant installation

Avec le Dell en 0.12.16 et l’Acer en 0.12.8, des dimensions identiques de 1920 × 1080 pour la sortie, la racine X11, le jeu et son enfant ont coexisté avec une zone éclairée d’environ 614 × 384. Après sortie et retour en plein écran par Alt + Entrée, le jeu a enregistré 800 × 500. L’enfant centré faisait 1728 × 1080 à x = 96. Le joueur a confirmé deux bandes latérales internes et aucune fuite. Après un autre transfert, Wayland annonçait 1920 × 1080 à 100 %, la racine X11 et le jeu 4800 × 2700, l’enfant 4320 × 2700 à x = 240. Ne pas modifier un enfant centré. Attendre l’accord de la racine et de Wayland avant tout redimensionnement. La modification des dimensions du cadre ne garantit pas un changement de format de rendu par le jeu.

Reprendre avec une image 16:9 sur la sortie externe, puis comparer les quatre coins, les dimensions de chaque couche et la capture à chaque transfert. Ne pas injecter automatiquement Alt + Entrée, qui change les préférences du jeu.

## Contrôles 0.12.18 du 30 décembre 2026

Sur le jeu réel avec les versions précédentes, la fenêtre X11 du jeu mesurait 1920 × 1080 et la surface enfant unique à l’origine 4800 × 2700. La réduction ciblée de cet enfant à la taille du parent a corrigé le zoom selon le joueur. La taille de la racine X11 peut elle-même être périmée. Sur la dalle à 250 %, réduire systématiquement à la taille logique de 1536 × 960 a produit l’effet inverse. Ne pas extrapoler la résolution à partir du facteur entier.

Banc indépendant GNOME 51.2 sans écran physique, Waypipe 0.11.2 avec H.264 demandé et Xwayland Satellite. Les deux extrémités Waypipe communiquent par socket local. Avec une seule sortie à 250 %, GDK3 donne 1536 × 960 et une échelle de 3, tandis que le mode courant de `wl_output` v4 donne 3840 × 2400. L’application X11 de test obtient bien 3840 × 2400 en plein écran.

Sur une sortie virtuelle à 100 %, une application X11 synthétique reproduit les propriétés du jeu, le marqueur Steam et l’identifiant de la fenêtre active. Le processus `game_geometry.py` ramène l’enfant unique sans identifiant de processus de 4800 × 2700 à 1920 × 1080. Le parent conserve ses dimensions. Le scénario de contrôle avec deux enfants laisse la surface surdimensionnée intacte. Le processus auxiliaire s’arrête normalement à la fermeture de son entrée. Vérifier encore en partie avec les deux compagnons mis à jour, notamment après perte de focus et transfert entre moniteurs.

## Contrôles 0.12.17 du 30 décembre 2026

Sur une session indépendante GNOME Shell 51.2, trois moniteurs virtuels reproduisent les sorties 1366 × 768 et 1920 × 1080 à 100 %, puis 3840 × 2400 à 250 %. Une fenêtre GTK en plein écran simule le titre du compositeur. Son identification est simulée, les signaux et opérations de Mutter sont réels. Le trajet 1366 × 768 → 1536 × 960 logiques → 1920 × 1080 → 1366 × 768 → 1536 × 960 → 1366 × 768 déclenche exactement quatre cycles. Aucun cycle entre les sorties à 100 %. Au retour, Mutter peut replacer momentanément la fenêtre sur l’ancienne sortie lors du retrait du plein écran. Le contrôleur rétablit la destination choisie. Un second essai confirme le trajet aller-retour depuis le 1080p vers la dalle et la commande de secours à destination du principal. Vérifier encore l’image interne et l’absence de passage au noir sur le matériel réel.

Un client SDL Wayland simulant les titres et la bascule KWin avec identification simulée reçoit le code 97 après relâchement du clic. La trace Wayland sur le banc confirme le verrou, deux mouvements relatifs reçus par SDL, la libération via Super et la reprise au clic. Le contrôle ne mesure pas la caméra Proton.

Une seconde variante SDL ajoute une vraie sous-surface Wayland opaque et interactive de la taille du parent. Sur ce même banc plein écran, les deux versions livrent trois pressions du code 97. Avec la 0.12.16, le pointeur entre sur la sous-surface et aucun verrou ni mouvement relatif n’est confirmé. En 0.12.17, la trace contient deux confirmations de verrouillage. Quand la couche supérieure laisse le parent recevoir le pointeur, le client reçoit deux mouvements relatifs de 23 × 13, la libération et une nouvelle capture. Cette reproduction s’appuie sur la [couche KWin 6.8.4](https://github.com/KDE/kwin/blob/v6.8.4/src/backends/wayland/wayland_layer.cpp#L29-L36), le [verrou sur le parent](https://github.com/KDE/kwin/blob/v6.8.4/src/backends/wayland/wayland_output.cpp#L504-L525) et le [contrôle de focus de Mutter 51.2](https://github.com/GNOME/mutter/blob/51.2/src/wayland/meta-wayland-pointer-constraints.c#L462-L514).

Sur les machines physiques en 0.12.16 et 0.12.8, le compositeur est reconnu mais le joueur confirme que le pointeur sort et que Ctrl droit reste sans effet. Après déplacement, le moniteur Wayland interne annonce 1920 × 1080 tandis que la racine X11 annonce 4800 × 2700. Au retour sur la dalle, la racine retrouve 1536 × 960 mais le jeu atteint 12000 × 6750. Un redimensionnement X11 unique sur la fenêtre active plein écran vérifiée la ramène à 1536 × 960, confirmé après trois secondes puis à la mesure suivante. Aucun réglage d’affichage global modifié.

## Contrôles 0.12.16 du 30 décembre 2026

Sous GNOME Shell 51.2 sans GPU, le banc lance réellement KWin et les deux extrémités de Waypipe 0.11.2 sur un socket local à la place de SSH. Les trois scénarios isolés utilisent une fenêtre GTK3, en Wayland, en X11 puis en X11 avec profil de jeu. Les trois fenêtres sont mappées sur une seule sortie de 1366 × 768. Les deux extrémités reçoivent `--video=h264,bpf=1000000`. L’environnement final désactive MangoHud. Les deux libellés de lancement tiennent dans 300 pixels sans troncature.

En simulant le refus de lire le seul lien `/proc/PID/exe` de KWin, le contrôle accepte le compositeur de la session de jeu à partir de sa filiation réelle et de son instant de démarrage. Il refuse les deux compositeurs applicatifs et les autres processus. Le test ne confirme ni le verrouillage externe du pointeur, ni la rotation de la caméra dans Proton, ni le débit réel, ni l’encodage GPU. Pour le contrôle physique, relancer une session de jeu après mise à jour et suivre la [recette caméra](ASSISTANT.md#caméra-en-plein-écran-isolé).

## Comparaison sur deux machines

Le 29 décembre, le Dell exécutait le compagnon et l’extension 0.12.14 avec le compagnon distant 0.12.8. En partie isolée, le journal indiquait un transport standard. Mesure du compteur de réception de l’interface pendant 30 secondes, 150 intervalles de 200 ms, sur un lien à 1 000 Mbit/s. Moyenne de 611,6 Mbit/s, 95e centile à 973,7 et pic à 976,1. L’interface inclut les autres flux. Ces pointes sont compatibles avec des saccades réseau sans établir leur cause unique. Avec la rétention activée, le titre de KWin indiquait un pointeur libre et le compagnon refusait le PID du compositeur lancé par son service. L’exécutable possède la capacité `cap_sys_nice`. Le refus de lecture du lien d’exécutable reste une hypothèse.

Le 30 décembre, test du code 0.12.16 avec la Calculatrice GNOME sur le même hôte distant via SSH, Waypipe 0.11.2 des deux côtés et une session GNOME de test sans GPU. L’option H.264 est passée dans les deux modes. En compatibilité accrue, KWin démarre en plein écran. Malgré l’environnement de test avec MangoHud activé, KWin et la calculatrice reçoivent `DISABLE_MANGOHUD=1`, sans variable d’activation. En mode normal, la surface Vulkan échoue sur ce banc dépourvu de périphérique compatible. Le nouvel essai avec `GSK_RENDERER=cairo` limité à la calculatrice fonctionne. Les sessions de calculatrice ont été fermées après vérification. Le jeu en cours n’a pas été relancé.

Après installation sur le Dell, reprendre la même scène animée, sur le même moniteur et à la même cadence. Vérifier la capture au clic et la libération par Super, puis comparer les compteurs réseau sur 30 secondes. Avec [Waypipe 0.11.2](https://man.archlinux.org/man/waypipe.1.en), la cible en bits par image concerne les tampons compatibles. Le journal confirme la demande de compression, pas le débit ni les images effectivement encodées.

## Bureau isolé par application

Sur GNOME Shell 51.2 sans écran physique, une sortie virtuelle de 1366 × 768 héberge KWin démarré par `dd.backend._start_waypipe` en mode application. Le banc remplace SSH par le client et le serveur Waypipe reliés par socket local. La fenêtre GTK 3 est affichée sur une seule sortie de 1366 × 768, en Wayland natif puis en X11 via `--xwls`. Un deuxième essai Wayland natif à 1600 × 900 confirme cette adaptation. Le banc ne vérifie ni SSH, ni le focus, ni le passage entre moniteurs physiques. Compléter par la [recette à deux postes](ASSISTANT.md#bureau-isolé-par-application).

## Caméra dans KWin imbriqué

Le plein écran isolé sur le Dell 0.12.11 fonctionne visuellement, mais le joueur a signalé une rotation très rapide et un curseur qui sort encore de la fenêtre. Le réglage des barrières directes ne ciblait pas KWin. La 0.12.13 ajoute un contrôleur local de capture sur la session de jeu vérifiée. [Procédure de jeu](ASSISTANT.md#caméra-en-plein-écran-isolé).

Sous GNOME Shell 51.2 isolé, une fenêtre GTK simulant les deux titres de KWin avec identification simulée reçoit trois bascules dans la séquence clic, deuxième clic sans effet, Super, nouveau clic. Le contrôle du PID a été vérifié séparément avec le compositeur KWin et le processus D-Bus frère refusé. Les essais ne valident pas la caméra Proton, l’interaction avec l’inhibition de raccourcis du compositeur ou un changement de focus durant la commande. Le menu Steam et le jeu partagent une même fenêtre KWin. Le contrôleur ne lit que les masques nécessaires pendant le focus vérifié et ne journalise aucune touche. Une pression de moins de 16 ms peut passer entre deux lectures.

Échap et Espace du clavier Bluetooth du Dell sont confirmées dans la fenêtre GTK de contrôle puis en partie sous Proton. Le premier lancement est resté noir plus de quatre minutes sur la fenêtre source 1920 × 1080 de l’Acer malgré le focus clavier. Après échec de la fermeture normale, arrêt ciblé du processus bloqué et relance à paramètres identiques dans le même Steam. Premières images animées environ vingt secondes après le démarrage de l’exécutable, menu confirmé. Cause non établie. PhysX 0, sensibilité 6 et lissage désactivé relus dans les fichiers. Valeurs effectives en partie à vérifier.

Sur le Dell 0.12.11, KWin indique que le pointeur est libre et la caméra ne suit pas. Un essai ponctuel de bascule par le clavier virtuel de Mutter ne donne aucune confirmation de capture. La version installée ne contient pas encore le contrôleur de capture de l’extension. Sur le banc GNOME sans GPU, la fenêtre externe KWin garde une taille de 0 × 0 et ne reçoit pas le focus, même avec une fenêtre GTK mappée à l’intérieur. Ce banc valide la géométrie interne uniquement.

## Bureaux et jeu

Le 29 décembre 2026, mesure sur le jeu réel, Dell 0.12.10 et Acer 0.12.8. Le mode direct H.264 demandait 1920 × 1080, mais la surface X11 globale mesurait 5590 × 3480 et le jeu 3840 × 2400 en (1750,1080). Après fermeture normale du jeu, synchronisation Steam et relance avec `game-isolated`, la surface et le jeu mesurent tous deux 1920 × 1080 en (0,0). Image complète et disparition de l’ombre sur les autres écrans confirmées par l’utilisateur. Le fichier de préférences indiquait toujours 1366 × 768 dans les deux cas. L’essai ne sépare pas les effets du transport et de l’isolation. Vérifier séparément le déplacement du jeu réel vers la dalle à 250 %.

En 0.12.11, un seul choix plein écran dans le menu. Sous GNOME 51.2 isolé, une fenêtre GTK de 1510 × 902 auparavant à cheval sur deux moniteurs est ramenée après dépôt à 1338 × 739 en (1934,12). Le tampon et l’acteur, marges comprises, tiennent dans le moniteur de 1366 × 768 en (1920,0). Retour vérifié sans erreur JavaScript. Voir [cadre Mutter](https://mutter.gnome.org/meta/method.Window.get_frame_rect.html) et [tampon client](https://mutter.gnome.org/meta/method.Window.get_buffer_rect.html).

Sur le Dell, avant la modification demandée, une seule fenêtre X11 Codex apparaissait dans la liste des clients avec `_NET_WM_DESKTOP=4294967295`. Après passage de `org.gnome.mutter workspaces-only-on-primary` à false, la même fenêtre annonce 0 (premier bureau). Valeurs relues après le changement. La présence visuelle d’un doublon résiduel dans l’aperçu reste à vérifier avec les extensions de personnalisation actives. Voir [GNOME](https://help.gnome.org/gnome-help/multitasking-workspace-behavior.html) et [EWMH](https://specifications.freedesktop.org/wm/latest/ar01s05.html).

Avec GNOME 51.2 isolé, extension active, KWin 6.8.4, Waypipe 0.11.2 et Xwayland Satellite, le lanceur transmet les arguments au processus de session. La sonde GTK X11 voit un seul écran et passe de 1280 × 720 fenêtré à 1920 × 1080 plein écran puis 1366 × 768 après transfert par Mutter. Les deux moitiés Waypipe communiquent localement, sans SSH ni jeu réel. Le banc sans périphérique DRM rapporte un acteur KWin externe non visible de 0 × 0. Ces mesures valident la négociation des tailles, pas les pixels, les clics, la charge réseau ou le résultat sous Proton. Recette matérielle dans [le guide](ASSISTANT.md#plein-écran-sur-un-seul-moniteur).

## Revue GNOME et Fedora

- GNOME Shell 51.2 en session privée, 20 activations et désactivations de l’extension 0.12.10, états ACTIVE puis INACTIVE vérifiés à chaque cycle, sans erreur JS observée. Contrôles de syntaxe, schémas, traductions, menus et droits de lancement. Le nouveau profil n’ajoute aucun signal ou processus dans le Shell et ne modifie aucune fenêtre par son titre. Le compagnon Python lance les processus sur un bus privé. Voir les [règles de revue GNOME](https://gjs.guide/extensions/review-guidelines/review-guidelines.html).
- ZIP avec XML du schéma et sans cache compilé, conformément au [fonctionnement de GNOME 44 et suivants](https://gjs.guide/extensions/development/preferences.html). RPM privé avec schéma compilé localement, aide de lancement vérifiée après extraction et [KWin](https://packages.fedoraproject.org/pkgs/kwin/kwin/) en suggestion facultative. Vérification des empreintes et du fichier desktop.
- Pas de certification de publication. Licence privée, UUID d’exemple et URL de support à régler avant soumission. Le RPM local embarque un arbre déjà construit. Une revue Fedora du paquet source, des dépendances, de la licence et une construction propre restent nécessaires. Guide Fedora de revue inaccessible durant le contrôle, rpmlint absent. Ne pas confondre tests locaux et acceptation par les dépôts.

Pour Codex, la sortie virtuelle de 1366 × 768 à 100 % partage le bureau avec un écran de 1920 × 1080 à 100 % et une dalle de 3840 × 2400 à 250 %. Le rapport entre le bureau XWayland et les coordonnées logiques GNOME est ici de 3. La fenêtre mesurait 1246 × 788, avec une hauteur minimale X11 de 2363, soit environ 788 logiques. Après `distributed-desktops window-tools fit-codex`, mesure de 1246 × 648 à 60 pixels de chaque bord. Ce réglage ponctuel réduit les minima de la fenêtre courante. L’application peut les rétablir. Cette mesure ne démontre pas que le jeu présente la même contrainte.

## Validation Dell et Acer du 29 décembre 2026

Le test matériel a utilisé les RPM 0.12.6 avec des commandes équivalentes aux nouveaux profils. Le démarrage direct en plein écran sans la dalle interne, avec 1920 × 1080 dans le moteur et la fenêtre, a donné une image complète confirmée sur le Dell externe. Après réactivation à 250 %, le jeu pouvait rester stable au repos puis passer à 3840 × 2400 à la reprise du focus. Avec les deux sorties à 100 %, la sortie du plein écran a donné 1863 × 1048 avec un débordement, un aller-retour bref puis 46,5 secondes stables. La topologie et l’échelle ont changé ensemble, ce test ne permet pas d’isoler une cause unique.

Dans GNOME 51.2 isolé, une fenêtre GTK 800 × 600 au titre DX9 en (560,256) a reçu quatre barrières. Les mouvements relatifs ont été bornés à x=560…1359 et y=256…855. Après Super + Maj + F11, zéro barrière et passage à x=2360 sur l’autre écran. Vérifier en partie réelle après installation sur les deux postes. L’émulation ne valide pas les mouvements relatifs de caméra sous Proton.

Sur Meta-0 en 1366 × 768, O-Tiling avec marges de 60 pixels et Smart Gaps désactivé a partagé Codex en 603 × 648 puis rétabli 1246 × 648 après retrait des fenêtres de test. La réduction ponctuelle de la taille minimale ne garantit pas que toutes les vues internes de Codex restent utilisables.

## Essais antérieurs de la version 0.12.7

Le diagnostic initial est conservé au commit a584f0a. Les deux RPM actifs pendant les essais étaient en 0.12.6. La commande corrigée a été reproduite directement dans la session Steam Waypipe sur Acer. Le placement corrigé a été testé dans une session GNOME 51.2 isolée. La recette intégrée après installation des deux RPM reste à faire.

### Dépôt sur le virtuel

Avec GNOME Shell headless, deux sorties 1920 × 1080 et 1366 × 768 et une fenêtre GTK 4, le pointeur virtuel a effectué un glissement Super + bouton gauche. Le module WindowRecovery du projet a reçu les signaux de Mutter. Le banc classe la deuxième sortie comme virtuelle, sans O-Tiling et sans RDP. Mesures en pixels logiques.

| Décalage | Avant relâchement | Après contrôle | Second relevé |
|---|---|---|---|
| 0 | (1920, 100) 1200 × 900 | (1920, 0) 1200 × 768 | stable |
| 312 | (1920, 400) 1200 × 900 | (1920, 312) 1200 × 768 | stable |

La version initiale laissait dépasser 220 pixels en bas. La correction utilise le moniteur de départ et celui de fin du déplacement. Les tests GJS couvrent les recouvrements volontaires, tailles minimales, exclusions, redimensionnements manuels et déplacements au clavier. Les tuiles privées des extensions tierces ne sont pas toutes identifiables.

### Borderlands 2 sur Acer

Le processus Launcher.exe possédait la fenêtre « Assistant de lancement Borderlands 2 » de classe steam_app_49520. Il suffisait à maintenir Steam occupé. Après fermeture normale de cet assistant, la commande ci-dessous a été transmise à Steam déjà ouvert via Waypipe sans MangoHud.

```sh
steam -applaunch 49520 -NoLauncher -Windowed -ResX=1280 -ResY=720
```

Le journal Steam a signalé une attente de décision Cloud (syncfailed). Après réponse, le lanceur a cédé la place à Borderlands2.exe. Fenêtre DX9 en état Normal, PID associé vérifié, jeu visible confirmé sur Dell. Aucune preuve que MangoHud soit en cause. Le menu distingue le mode prévu de la demande transmise. Les sorties tardives de Waypipe en erreur laissent un code filtré dans le journal du compagnon. Les sondes distinguent une action Cloud, le lanceur, les autres processus et le jeu. La fenêtre de cinq minutes des événements de suivi est bornée au dernier lancement du compagnon.

Le jeu a reçu les arguments mais a imposé 1920 × 1080 puis 1920 × 1055 dans ses contraintes X11. Après stabilisation confirmée, 140 relevés à intervalles de 40 ms montrent une taille constante et un aller-retour de position. Origine du clignotement non établie. La 0.12.7 exclut cette fenêtre des deux ajustements automatiques par précaution. Aucun réglage O-Tiling changé par le compagnon.

## Contrôle avant diffusion

| Parcours | Changement | À vérifier en session GNOME 51 |
|---|---|---|
| Coin actif | Survol sans barrière entre écrans | Tester le moniteur externe et la traversée vers le Dell. Vérifier l’absence de double bascule et le plein écran. |
| Version active | Comparaison du compagnon et du code chargé | Vérifier Mon identité, puis doctor --bridge après reconnexion. |
| Catalogue | Deux choix par application autorisée | Tester Normal et Compatibilité accrue avec une application Wayland, une application X11 et un jeu. Vérifier le plein écran sur une seule sortie avec demande H.264 et sans MangoHud en mode isolé et le refus si la capacité disparaît. |
| Borderlands 2 | Profil du jeu reconnu par le compagnon | Contrôler la fenêtre en mode normal, le plein écran et la caméra en mode isolé. Vérifier qu’une instance Steam déjà active reste ouverte. |
| Écran virtuel décalé | Rendre les coins de la barre de titre accessibles | Rejouer le déplacement haut puis bas de la recette du bureau étendu. Contrôler la stabilité après reconnexion et la désactivation dans Écrans. |
| O-Tiling | Priorité dès l’activation et jusqu’à la fin de la désactivation | Avec une fenêtre de test, vérifier la mention dans Fenêtres Waypipe avant et après bascule. Contrôler le placement sans lancer de jeu ni modifier la topologie. Interrompre l’essai en cas de clignotement. |
| Fenêtres Waypipe sans O-Tiling | Ajustement à la zone utile sans intervention pendant le glissement | Ouvrir Steam en mode fenêtré. Le déplacer par la souris puis au clavier entre deux écrans de tailles et échelles différentes. Vérifier les quatre bords, le retour à la taille précédente, le redimensionnement manuel et le plein écran. Garder une fenêtre locale comme témoin. |
| Installation seule | Détection du compagnon absent dans les préférences et accès à l’ajout depuis le menu vide | Profil vierge, libellés français et anglais |
| Reconnexion | Accord par poste, profil unique et trousseau, refus expliqué | Redémarrer, renouveler le mot de passe du partage, connecter, révoquer, vérifier le refus |
| Placement | Apprentissage après stabilisation et restauration unique | Écran à gauche, échelles différentes, déconnexion et nouveau numéro Meta |
| Activités sur le poste écran | Activation de la connexion après stabilisation de la fenêtre | Démarrer avec Activités visible sur le poste écran, tester avec Remmina fermé puis déjà lancé. Quitter le plein écran et vérifier que le choix est conservé. |
| Survol | Le focus du pointeur ne recadre plus la liste | Laisser les lignes du haut et du bas partiellement visibles et déplacer la souris de l’une à l’autre sans actionner la molette |
| Catalogue long | Molette et pavé tactile, maintien du focus visible, navigation par page | À 100 et 150 %, défiler puis cliquer au milieu et en fin de liste. Vérifier les flèches, Début, Fin, Page suiv., Page préc. et la sortie vers le menu parent |

La revue est statique et automatisée. Aucun essai graphique réel dans le bac à sable. Les erreurs NLA du Dell ne suffisent pas à identifier la cause d’un changement de mot de passe.

Avant publication, choisir une licence compatible et une identité de publication à la place de la licence privée et de l’UUID d’exemple. Prévoir la distribution du compagnon hors ZIP, vérifier les appels externes, les consentements, le presse-papiers et le nettoyage à la désactivation selon les [règles de revue GNOME](https://gjs.guide/extensions/review-guidelines/review-guidelines.html). Le ZIP Shell 51 reste expérimental.

## Contrôles de base


| Situation | Friction constatée | Décision et contrôle |
|---|---|---|
| Retrouver un ordinateur connu | Les interfaces et empreintes repoussaient les profils sous la ligne de flottaison | Accueil sur les profils. Identité, version et boutons de copie dans un onglet dédié. |
| Ajouter un poste sur câble | Confusion entre interface du pair et interface locale | Nom facultatif. Interface proposée à l’enregistrement pour une route privée directe unique. Un champ explicite reste prioritaire. Tests de refus avec passerelle, boucle locale, entrée invalide et routes ambiguës. |
| Choisir les clés | Obligation de vider le chemin avant de sélectionner un autre fichier | Le sélecteur remplace la valeur après choix. Une annulation conserve le chemin. La clé Waypipe reste facultative pour les bureaux. |
| Accorder des droits | Alias commençant par un tiret rejeté tardivement. Activation proposée sans lecture. | Validation avant inspection ou sauvegarde. Aucun droit ajouté implicitement. |
| Reprendre après veille | La disparition d’un poste pouvait faire croire à la perte du profil | Dans Activités, les cartes laissent place au nom et à l’état de connexion. À la reprise, relecture avant confirmation. |
| Parcourir un grand catalogue | Shell décide du défilement à l’ouverture, avant la réponse distante | Zone défilante verticale indépendante. Hauteur maximale de 46 % de l’écran ou 30 % en hybride. Test de 100 lignes, focus clavier, page suivante et retour. |
| Comprendre un refus | Des titres sans action semblaient lançables. Les diagnostics mélangeaient droits, clés et transport. | Mention Catalogue uniquement, accès aux préférences, test Waypipe distinct, codes techniques repliés et échecs de recherche signalés. |
| Utiliser la dalle de l’Acer | Confusion entre bascule de session et extension physique | Aperçu local distinct des cartes. GNOME gère le placement et sa confirmation. Un moniteur virtuel seul ne permet pas d’identifier le client. |

## Recette sur matériel

1. Avec les profils existants, ouvrir le menu puis Activités avec Super. Vérifier le focus et la lisibilité à deux facteurs de zoom. Contrôler le chevauchement avec les fenêtres et le champ de recherche. Annuler une bascule et vérifier que Remmina reste visible.
2. Ouvrir un catalogue de plus de 100 éléments. Atteindre les deux extrémités à la molette, au pavé tactile et au clavier. Passer à la page suivante puis revenir. Ouvrir la confirmation et l’annuler. Le contrôle actif doit rester visible.
3. Déconnecter puis rétablir la liaison hors de tout travail distant. Le profil doit rester visible et les cartes revenir sans rejouer de lancement. Refaire le test après veille et verrouillage.
4. Dans les préférences, tester le contrôle puis Waypipe. Un refus doit expliquer la prochaine action. Vérifier ensuite visuellement une fenêtre de Calculatrice. Ne renouveler une invitation que si le diagnostic le justifie.
5. Connecter Remmina depuis l’Acer au Dell. Vérifier le nouvel écran dans le schéma, le positionner dans GNOME et déplacer une fenêtre vide. Vérifier que les écrans existants gardent leur ordre après reconnexion.

## À mesurer ensuite

Priorité aux obstacles observés sur matériel. Relever l’étape où l’utilisateur hésite, les libellés qu’il comprend, le premier échec et sa capacité à le corriger sans terminal. Contrôler avec Orca l’annonce du nom, du bureau actif et des erreurs. Les cartes restent une surcouche et peuvent recouvrir des vignettes sur un petit écran. Le test Waypipe vérifie des prérequis, seul l’affichage réel valide le lancement.
