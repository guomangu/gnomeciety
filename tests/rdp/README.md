# Transition EIS et écran virtuel sous GNOME 51

Depuis la racine du dépôt sur Fedora avec libei-devel 1.6, PyGObject, GNOME Shell, WirePlumber, PipeWire et le module pipewiresrc de GStreamer

```sh
mkdir -p build/rdptest
gcc -Wall -Wextra -I/usr/include/libei-1.0 tests/rdp/seat.c -lei -o build/rdptest/seat
python3 tests/rdp/lab.py
```

Le lanceur crée un HOME, un bus, un répertoire d’exécution et un Shell jetables. Ne pas lancer les sous-commandes internes. Le pilote driver.js charge les classes InputShare, DisplayLink, DisplayResume et WorkspaceBridge du projet. Le premier écran virtuel de 1280 × 720 représente la dalle. Le pilote observe l’arrivée du second via les signaux de GNOME.

La CLI de test remplace SSH, Lan Mouse et Remmina. Elle ouvre les sessions Mutter InputCapture, RemoteDesktop et ScreenCast. seat.c attend les périphériques libei sans injecter ni enregistrer de saisie. Le test retarde volontairement la fermeture de 250 ms, vérifie la réponse du pont pendant la négociation et la présence du moniteur, puis exige une nouvelle capture avec la seule dalle initiale. PASS 3 confirme une première ouverture manuelle et deux reprises automatiques sur le même Shell. Entre les cycles le pilote reconstruit DisplayResume à partir du seul variant enregistré et la CLI vérifie les arguments de reprise. Les avertissements des portails ou de systemd dans le bus isolé ne constituent pas le verdict. Voir [les autres tests](../README.md).

## Rangement des fenêtres après retrait

Depuis la racine, avec GTK 4 et les services indiqués plus haut, exécuter séparément les commandes suivantes. Ces scénarios n’utilisent pas le binaire seat.

```sh
python3 tests/rdp/lab.py --windows
python3 tests/rdp/lab.py --tiler
```

Le premier scénario utilise des bureaux fixes. Le second charge une copie temporaire de l’extension O-Tiling installée dans le compte local (testée en 2.13.00) dans un Shell jetable avec bureaux dynamiques limités au principal. Le pilote `windows.js` crée de vraies fenêtres GTK, vérifie les affectations après 6,2 secondes pour chaque retrait, lit les arbres de tuiles du banc et vérifie qu’une nouvelle fenêtre prend plus de 75 % de chaque dimension du bureau vide. L’extension livrée n’importe aucun module tiers. En cas de changement d’API d’O-Tiling, vérifier le lecteur des arbres dans le pilote. Voir les [observations Mutter](../../STATUS.md).

## Trois écrans et O-Tiling

Exécuter `python3 tests/rdp/lab.py --dell` depuis la racine, sans autre banc GNOME simultané. Le test charge le pilote avant O-Tiling avec les bureaux dynamiques limités au moniteur principal. Deux écrans virtuels fixes simulent les sorties locales. Une fenêtre occupe chacun des deux premiers bureaux et une autre reste sur le moniteur secondaire. Le flux PipeWire ajoute puis retire un troisième écran, vide puis occupé par deux fenêtres.

Le test surveille les changements de bureau actif, les déplacements transitoires des fenêtres locales, les disparitions et les réaffectations après rangement. Il vérifie la cohérence des tuiles et la place disponible pour une nouvelle fenêtre. Une fenêtre visible sur tous les bureaux du secondaire reste contrôlée sur son moniteur, sans lui imposer de numéro de bureau. Le verdict exige aussi l’absence des assertions `meta_workspace_get_work_area_for_monitor` et `meta_monitor_manager_get_logical_monitor_from_number` dans les diagnostics de la session privée. Le code de sortie fait foi, même si les positions finales semblent correctes.
