# Première connexion du Dell à l’Acer · 0.12.31

Dans les exemples, Dell désigne le poste d’affichage et Acer le poste distant. Remplacer les noms, comptes, adresses et interfaces fictifs par ceux des deux postes. Lancer les commandes du projet à la racine du dépôt.

Cette recette vise deux sessions GNOME 51 du même propriétaire, Ultramarine 45 x86_64 et le câble existant. Seuls les paquets s’installent avec sudo. Garder les sessions déverrouillées. Aucun accès WAN, lancement distant ou changement de bureau n’est nécessaire. Les commandes supposent que l’accès SSH habituel à l’Acer fonctionne déjà.

## Retrouver son identité dans GNOME

Ouvrir `gnome-extensions prefs distributed-desktops@example.org` sur l’Acer.
Dans l’onglet **Mon identité** des préférences, relever le nom, le compte et l’adresse
du câble. Sur le Dell, dans **Ajouter un ordinateur**, choisir un alias
comme `acer`, puis renseigner ces trois valeurs. L’interface réseau du
formulaire est celle du **Dell** vers l’Acer. Chaque presse-papiers est local.

Comparer l’empreinte publique du serveur avec celle attendue lors de la
connexion. Elle est distincte de celle de la clé de contrôle du Dell.
Les droits entrants et l’option **Réglages → Autoriser le changement de bureau**
restent à gérer sur l’Acer. Pour un profil déjà opérationnel, conserver
les clés et suivre [la mise à jour](BASCULE.md).

## Modifier un profil existant

Dans Ordinateurs, ouvrir la ligne du profil existant. Sur le Dell, le champ
de contrôle désigne la clé privée locale, par exemple `~/.ssh/dd-control`.
Laisser Waypipe vide pour les bureaux et le catalogue, avec le lancement
d’applications désactivé. Le compte SSH contient seulement le nom du compte
distant. Saisir le nom de l’interface locale seule, sans adresse ni annotation.
Le profil inverse sur l’Acer nécessiterait son propre appairage.

## 1. Acer · vérifier le serveur existant

```sh
id -un
ip -4 route get 10.23.45.10
systemctl is-active sshd
ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Attendre le compte compte_distant, une route par enp2s0 avec source 10.23.45.20 et sshd actif. Si le nom diffère, le remplacer dans toutes les commandes Dell. Si le service est inactif, vérifier d’abord sa configuration et ses restrictions LAN. Ne pas ouvrir le pare-feu ni exposer SSH sur Internet pour cette recette.

## 2. Dell · vérifier l’identité puis installer

```sh
ip -4 route get 10.23.45.20
ssh-keygen -F 10.23.45.20 -l -E sha256
(cd dist && sha256sum -c SHA256SUMS)
```

La route attendue passe par enp1s0 avec source 10.23.45.10. Comparer la ligne ED25519 à l’empreinte du serveur relevée sur l’Acer. Si elle est différente ou absente, arrêter ici. Ne supprimer aucune entrée connue. Le RPM local est privé et non signé. Installer uniquement après contrôle des empreintes.

```sh
make install-rpm && make check-rpm
unset DD_SIMULATE
mkdir -p -m 700 ~/.ssh
test -e ~/.ssh/dd-control || test -e ~/.ssh/dd-control.pub || ssh-keygen -t ed25519 -f ~/.ssh/dd-control -C dd-dell
```

Choisir une phrase secrète. Si les fichiers existent, ne continuer que si cette paire est dédiée à ce projet. Ne jamais transférer le fichier privé. En cas de réinstallation, conserver les paramètres actuels. Le programme refuse d’écraser un profil différent.

```sh
distributed-desktops-pair client --id acer --name Acer --user compte_distant \
  --address 10.23.45.20 --interface enp1s0 --key ~/.ssh/dd-control
scp -F /dev/null -o BindInterface=enp1s0 -o StrictHostKeyChecking=yes \
  -o HostKeyAlgorithms=ssh-ed25519 -o ForwardAgent=no \
  dist/distributed-desktops-0.12.31-1.um45.x86_64.rpm ~/.ssh/dd-control.pub compte_distant@10.23.45.20:
sha256sum dist/distributed-desktops-0.12.31-1.um45.x86_64.rpm
ssh-keygen -E sha256 -lf ~/.ssh/dd-control.pub
```

Le transfert utilise l’accès personnel SSH existant et dépose deux fichiers dans le dossier personnel de l’Acer. Si l’accès habituel dépend d’un alias SSH ou si les fichiers de destination existent déjà, copier ces deux fichiers manuellement dans un dossier neuf et adapter les chemins. Garder visibles le condensat du RPM et l’empreinte de la clé du Dell.

## 3. Acer · installer et autoriser ce Dell

```sh
cd ~
sha256sum distributed-desktops-0.12.31-1.um45.x86_64.rpm
```

Comparer le condensat au Dell avant de continuer.

```sh
sudo dnf install ./distributed-desktops-0.12.31-1.um45.x86_64.rpm && /usr/bin/distributed-desktops --version
unset DD_SIMULATE
distributed-desktops-pair host --id dell --source 10.23.45.10 --public-key ~/dd-control.pub
```

Saisir l’empreinte complète SHA256 de la **clé du Dell** lue sur le Dell, différente de la clé serveur de l’étape 1. L’outil ajoute une entrée limitée à l’adresse du Dell et à la commande peer --stdio. Les droits entrants sont catalog.list et workspaces.list. Une clé déjà autorisée autrement est refusée. Les deux opérations d’appairage sont répétables avec des paramètres identiques.

## 4. Les deux postes · activer GNOME

Après sauvegarde des travaux, fermer et rouvrir la session GNOME si l’extension vient d’être installée. Une déconnexion peut interrompre temporairement le bureau étendu. Exécuter sur chaque poste depuis le terminal graphique du compte concerné.

```sh
unset DD_SIMULATE
systemctl --user daemon-reload
systemctl --user restart distributed-desktops.service
systemctl --user is-active distributed-desktops.service
gnome-extensions enable distributed-desktops@example.org
gnome-extensions prefs distributed-desktops@example.org
```

Sur l’Acer, dans **Réglages**, activer uniquement **Partager la liste des bureaux**. Sur le Dell, dans **Ordinateurs**, vérifier le profil Acer. Le bouton de diagnostic local reste hors ligne. Le test SSH est explicite.

## 5. Dell · contrôler la liaison réelle

```sh
unset DD_SIMULATE
ssh-add ~/.ssh/dd-control
systemctl --user import-environment SSH_AUTH_SOCK
systemctl --user restart distributed-desktops.service
distributed-desktops check-host acer
distributed-desktops check-host acer --connect
```

Si ssh-add ne trouve pas d’agent, ouvrir un terminal de la session GNOME avec l’agent SSH utilisateur disponible. Une réponse réelle doit afficher **simulation false**, **peer responded**, **ready true** et **missing []**. Vérifier ensuite les données.

```sh
distributed-desktops hosts list
distributed-desktops apps list acer --filter calc
distributed-desktops workspaces list acer
```

Un catalogue vide peut provenir du filtre. Tester sans --filter. Pour SESSION_LOCKED, déverrouiller localement l’Acer. Pour DENIED sur les bureaux, vérifier le partage et l’extension sur l’Acer. Pour HOST_OFFLINE, vérifier le câble, la route et le compte. Ne pas contourner un refus de clé. La connexion de contrôle seule ne valide pas Waypipe ou la diffusion.

## Retrait

Depuis le Dell, lancer `distributed-desktops revoke acer`. Sur l’Acer, retirer uniquement la ligne portant le commentaire final `distributed-desktops-control-dell` du fichier ~/.ssh/authorized_keys et retirer la seule entrée dell de peer_permissions dans le fichier de configuration du compagnon. Désactiver le partage si inutile. Ne pas retirer la clé SSH personnelle ni les clés du serveur.

Options vérifiées avec les manuels [sshd](https://man.openbsd.org/sshd.8), [ssh-keygen](https://man.openbsd.org/ssh-keygen.1) et [ssh_config](https://man.openbsd.org/ssh_config.5) le 28 décembre 2026. Client local OpenSSH 10.6p1.

## Extension installée mais non détectée

Si le catalogue fonctionne et que le pont renvoie UnknownMethod, conserver les clés et les profils. Depuis le bureau de l’Acer, vérifier le RPM avec `rpm -V distributed-desktops` et la détection avec `gnome-extensions info distributed-desktops@example.org`. Une vérification RPM silencieuse indique que les fichiers suivis sont conformes. Le processus GNOME Shell de la session en cours peut ne pas avoir découvert les nouveaux fichiers.

Après sauvegarde, fermer puis rouvrir la session graphique locale de l’Acer. Cette opération interrompt Remmina temporairement. Éviter toute fermeture forcée de session. Activer l’extension et autoriser la lecture dans Réglages comme à l’étape 4. Si elle est toujours invisible, consulter localement les seules lignes pertinentes avec `journalctl -b _COMM=gnome-shell --no-pager | grep -F distributed-desktops@example.org | tail -30`.

En 0.4.1 sur l’hôte, `distributed-desktops doctor --bridge` distingue fichiers présents, détection par GNOME et réponse de la liste. En 0.4.1 sur le client, `distributed-desktops workspaces list acer --diagnose` produit un résumé JSON y compris en cas d’erreur. Le code de sortie 2 signale une vérification négative. Un pair en 0.4.0 peut encore répondre BACKEND_MISSING. Pour conserver les erreurs du client 0.4.0, séparer stderr avec `distributed-desktops workspaces list acer >build/bureaux-acer.json 2>build/bureaux-acer.err` depuis le dépôt Dell.
