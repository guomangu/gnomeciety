# Premier changement de bureau sur l’Acer

Dans les exemples, Dell désigne le poste d’affichage et Acer le poste distant. Remplacer les noms, comptes, adresses et interfaces fictifs par ceux des deux postes. Lancer les commandes du projet à la racine du dépôt.

Le Dell a confirmé un aller-retour sur l’Acer avec trois bureaux disponibles. La bascule change le bureau actif de la session Acer. Elle ne diffuse aucune image et peut masquer Remmina sur le troisième écran. Prévoir un accès physique au clavier de l’Acer. Ne pas capturer sa dalle en retour. Les bureaux dynamiques peuvent être renumérotés ou disparaître.

## Revenir au bureau précédent depuis le menu GNOME

Installer la version 0.12.32 sur le Dell puis rouvrir sa session GNOME.
Le compagnon Acer 0.5.2 peut rester en place. Dans **Ordinateurs → Acer → Bureaux**,
repérer le bureau actif, choisir un autre bureau et confirmer. Attendre la
confirmation du bureau actif. Rouvrir **Bureaux** puis choisir **Revenir au bureau
précédent**. Vérifier la cible et confirmer à nouveau. Tester aussi **Annuler**,
qui doit laisser le bureau actif inchangé.

La proposition dépend d’une bascule effectuée dans ce menu. Une bascule
au terminal ne crée pas de raccourci. Si le bureau d’origine a disparu ou
si une autre personne a changé de bureau, relire la liste avant de choisir
une nouvelle destination. Garder un accès physique à l’Acer.

## Essai aller-retour avec les deux compagnons déjà autorisés

Sur le Dell, depuis la racine du dépôt, lancer `unset DD_SIMULATE` puis
`make essai-acer`. Suivre [les deux confirmations et le rapport](../recette/README.md).
Si le retour échoue ou est annulé, utiliser la vue Activités de l’Acer
pour retrouver le bureau d’origine. Les commandes individuelles ci-dessous
servent au diagnostic ou à la configuration initiale.

## Aperçu immédiat sur le Dell

Depuis le terminal GNOME du Dell, avec le service déjà installé et le code source 0.12.32, inspecter la cible sans changer de bureau ni de droit.

```sh
unset DD_SIMULATE
./distributed-desktops workspace-access outgoing acer show
./distributed-desktops switch acer 2 | tee build/apercu-acer.json
```

PREVIEW signifie que le bureau existe et est différent du bureau actif. local_permission décrit uniquement le profil du Dell. ALREADY_ACTIVE ne déclenche aucune action. Les identifiants d’une ancienne session ne doivent jamais être ressaisis.

## Contrôle des versions

Le numéro affiché dans le prompt du dépôt peut provenir de Cargo.toml. Sur les deux postes, vérifier la version installée et la présence des commandes avant de changer les droits.

```sh
rpm -q distributed-desktops
type -a distributed-desktops
/usr/bin/distributed-desktops workspace-access --help
/usr/bin/distributed-desktops switch --help
```

La version 0.5.0 accepte les deux commandes. À partir de 0.5.1, utiliser aussi `distributed-desktops --version`. Sur le Dell, `make check-rpm` attend exactement la version du dépôt, vérifie le chemin sélectionné et teste les deux sous-commandes. La CLI du dépôt se lance avec le préfixe ./ et ne met pas le RPM à jour.

## Mise à jour des postes déjà associés

Conserver les clés et les configurations. Ne pas relancer l’assistant d’appairage. Sur le Dell, vérifier les sommes puis transférer seulement le RPM au moyen de l’accès personnel existant. Adapter le compte si nécessaire. Ne pas utiliser la clé dd-control pour le transfert.

```sh
(cd dist && sha256sum -c SHA256SUMS)
rpmfile=distributed-desktops-0.12.32-1.um45.x86_64.rpm
sha256sum "dist/$rpmfile"
scp -F /dev/null -o IdentitiesOnly=yes -o BindInterface=enp1s0 \
  -o StrictHostKeyChecking=yes -o ForwardAgent=no "dist/$rpmfile" compte_distant@10.23.45.20:
make install-rpm && make check-rpm
```

Sur l’Acer, vérifier que le condensat est identique avant l’installation du RPM local non signé.

```sh
cd ~
rpmfile=distributed-desktops-0.12.32-1.um45.x86_64.rpm
sha256sum "$rpmfile"
```

```sh
sudo dnf --disablerepo='*' install "./$rpmfile" && /usr/bin/distributed-desktops --version
```

Vérifier que la version demandée apparaît. Si DNF échoue, interrompre la procédure et conserver le message complet. Le transfert ne constitue pas une installation. Sur le client 0.5.1, `check-host acer --connect` donne peer_version ou null si le pair n’annonce pas sa version. Vérifier alors directement sur l’Acer. Le champ missing ne concerne que les droits actuellement demandés.

Sur chaque machine, sauvegarder le travail puis rouvrir la session graphique pour charger les nouveaux modules du Shell. Cela interrompt temporairement Remmina. Depuis le terminal local de chaque session

```sh
unset DD_SIMULATE
systemctl --user daemon-reload
systemctl --user restart distributed-desktops.service
gnome-extensions enable distributed-desktops@example.org
```

## Autoriser uniquement le changement de bureau

Sur l’Acer, si le propriétaire autorise le Dell à changer le bureau actif, exécuter

```sh
distributed-desktops workspace-access incoming dell show
distributed-desktops workspace-access incoming dell allow
gnome-extensions prefs distributed-desktops@example.org
```

Dans Réglages, garder le partage de la liste actif et activer « Autoriser le changement de bureau ». L’option locale s’applique aux pairs disposant du droit correspondant. Laisser la session déverrouillée.

Sur le Dell, si nécessaire recharger la clé dans l’agent SSH de la session. Vérifier ensuite les droits négociés.

```sh
ssh-add ~/.ssh/dd-control
systemctl --user import-environment SSH_AUTH_SOCK
systemctl --user restart distributed-desktops.service
distributed-desktops workspace-access outgoing acer allow
distributed-desktops check-host acer --connect
distributed-desktops workspaces list acer
```

Attendre simulation false, route LAN, missing vide et workspace.activate dans effective. Ces permissions ne donnent aucun droit de lancement ou de capture.

## Essai et retour

Dans le menu Ordinateurs du Dell, ouvrir Acer puis Bureaux. Sélectionner la cible et lire l’avertissement. Annuler si le troisième écran doit rester visible. Pour le test en ligne de commande, choisir l’une des positions affichées, à partir de 1.

```sh
set -o pipefail
distributed-desktops switch acer 2 --apply 2> >(tee build/bascule-acer.err >&2) | tee build/bascule-acer.json
```

La réponse « oui » autorise une tentative. Entrée annule. VERIFIED signifie que le même bureau a été relu actif dans la même session. Contrôler visuellement l’Acer. Avant de revenir, relire la liste et vérifier quelle position correspond au bureau initial. Si c’est toujours le premier

```sh
distributed-desktops workspaces list acer
distributed-desktops switch acer 1 --apply | tee build/retour-acer.json
```

Si STALE_WORKSPACE, NOT_CONFIRMED ou UNKNOWN_OUTCOME apparaît, vérifier d’abord le bureau réel et relire la liste. Ne pas répéter automatiquement la demande. Le statut d’une opération se consulte avec distributed-desktops status suivi de son identifiant. Si la liaison est interrompue, revenir localement depuis la vue Activités de l’Acer.

## Retour à la lecture seule

Sur l’Acer, couper aussi l’option de changement dans les préférences si aucun autre pair ne l’utilise.

```sh
distributed-desktops workspace-access incoming dell deny
```

Sur le Dell

```sh
distributed-desktops workspace-access outgoing acer deny
distributed-desktops check-host acer --connect
```

Les profils, les clés, la lecture et le catalogue restent en place.
