# Transition EIS et écran virtuel sous GNOME 51

Depuis la racine du dépôt sur Fedora avec libei-devel 1.6, PyGObject, GNOME Shell, WirePlumber, PipeWire et le module pipewiresrc de GStreamer

```sh
mkdir -p build/rdptest
gcc -Wall -Wextra -I/usr/include/libei-1.0 tests/rdp/seat.c -lei -o build/rdptest/seat
python3 tests/rdp/lab.py
```

Le lanceur crée un HOME, un bus, un répertoire d’exécution et un Shell jetables. Ne pas lancer les sous-commandes internes. Le pilote driver.js charge les classes InputShare, DisplayLink, DisplayResume et WorkspaceBridge du projet. Le premier écran virtuel de 1280 × 720 représente la dalle. Le pilote observe l’arrivée du second via les signaux de GNOME.

La CLI de test remplace SSH, Lan Mouse et Remmina. Elle ouvre les sessions Mutter InputCapture, RemoteDesktop et ScreenCast. seat.c attend les périphériques libei sans injecter ni enregistrer de saisie. Le test retarde volontairement la fermeture de 250 ms, vérifie la réponse du pont pendant la négociation et la présence du moniteur, puis exige une nouvelle capture avec la seule dalle initiale. PASS 3 confirme une première ouverture manuelle et deux reprises automatiques sur le même Shell. Entre les cycles le pilote reconstruit DisplayResume à partir du seul variant enregistré et la CLI vérifie les arguments de reprise. Les avertissements des portails ou de systemd dans le bus isolé ne constituent pas le verdict. Voir [les autres tests](../README.md).
