# Essai guidé des bureaux

`cli.py` pilote l’essai depuis le dépôt. Le module `roundtrip.py` réutilise
la lecture et l’activation de `dd.switch`. Les deux commandes demandent
des accords distincts. Un refus au retour laisse le poste dans son état
courant. Le changement peut masquer Remmina et interrompre visuellement
le bureau étendu.

La première position désigne la cible dans la liste courante. Le retour
retrouve le bureau initial par son identité dans la même session. Une
position numérique n’est jamais réutilisée comme preuve d’identité.
Si un bureau disparaît, si quelqu’un sélectionne un autre bureau ou si
la route annoncée change, arrêter l’essai et vérifier l’écran de l’hôte.
Après un résultat incertain, ne pas répéter la commande automatiquement.

Le rappel `record` reçoit les résultats de l’aller (`outward`) et du
retour (`return`) sans identifiant de session, de bureau ou d’opération.
Seul un aller suivi d’un retour effectivement vérifiés constitue un succès.
Depuis la racine, lancer les tests simulés sans contact réseau avec
`python3 -B -m unittest discover -s tests -p test_roundtrip.py`.

Depuis le terminal GNOME du Dell à la racine du projet, exécuter
`unset DD_SIMULATE` puis `make essai-acer`. Le prévol vérifie le RPM
du Dell, la version du compagnon Acer et ses droits sur le LAN. Le Dell 0.12.18 accepte aussi les versions 0.5.2 à 0.5.4 et 0.6.0 à 0.6.1 ainsi que 0.7.0 à 0.7.2 et 0.8.0 à 0.12.5 et 0.12.8 à 0.12.17 sur l’Acer. Pour tester la correction des débordements X11 du jeu isolé, mettre à jour les deux compagnons en 0.12.18. Le prévol traite les prérequis Waypipe séparément. Le prévol réussi consigne la version distante dans le rapport.
Le test propose le bureau 1 ou le 2 si le premier est actif.
Avec un seul bureau, il s’arrête sans action. Pour imposer une cible,
utiliser `python3 -m recette.cli --target 1`.
Taper `oui` à chaque demande après vérification de l’écran de l’Acer.
Le fichier privé `build/aller-retour-acer-*.json` conserve les étapes
terminées. Vérifier que les deux étapes indiquent VERIFIED et que
`ready` vaut true à la racine. Ce lanceur reste dans le dépôt.
