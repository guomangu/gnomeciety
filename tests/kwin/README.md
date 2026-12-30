# Test natif sans GPU

Après compilation du module privé, lancer depuis la racine du projet sur un environnement de test sans DRM

```sh
bash tests/kwin/fixture.sh
python3 tests/kwin/lab.py
```

Le banc utilise un HOME temporaire et des bus privés. Le plugin de test attache un tampon wl_shm sur le parent du KWin de laboratoire. Sans backend de rendu, KWin déréférence un objet absent lors de l’entrée du pointeur. Seul le banc compile fixture.cpp avec accès aux membres privés et débranche les deux traitements absolus liés au rendu. Aucun de ces changements ne fait partie du module livré. lab.js crée la souris virtuelle, le pilote Python commande le vrai module via le transport du compagnon. Le relais transmet les événements à SDL X11 par Waypipe local et Xwayland Satellite.

NATIVE PASS demande quatre mouvements relatifs concordants, une recapture et une libération. Les traces Wayland de test restent dans build/kwin. Le test ne mesure ni le rendu GPU ni Proton ni le réseau physique. Exécuter aussi le banc de remplacement des surfaces du [dossier parent](../README.md).
