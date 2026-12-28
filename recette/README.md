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
