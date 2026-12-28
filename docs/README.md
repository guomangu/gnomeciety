# Guide des postes et dépannage

## Premier essai
Après configuration, utiliser le [contrôle de préparation](../README.fr.md#vérifier-un-pair-configuré) avant une première activation.

1. Sur chaque poste, exécuter `distributed-desktops doctor --json`. Vérifier la route avec `distributed-desktops doctor --route IP_PRIVÉE INTERFACE` en remplaçant les paramètres pour chaque sens. Attendre interface_matches et direct vrais. Aucun changement de disposition, pare-feu, VPN ou pilote.
2. Comparer sur l’Acer `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` à l’empreinte présentée au Dell pour la même clé. Utiliser uniquement une identité déjà vérifiée dans known_hosts. Le compagnon ignore ~/.ssh/config. Les clés privées de contrôle et Waypipe restent sur le Dell. Déverrouiller les clés dans l’agent local si nécessaire.
3. Sur l’Acer, réserver une ligne authorized_keys à la clé publique de contrôle avec le préfixe ci-dessous, suivi d’une espace puis de la clé publique. Adapter le chemin pour une installation personnelle. La clé Waypipe distincte reste interactive. Son accès est puissant, lire [les limites](../SECURITY.md) avant usage.

```text
restrict,command="DD_PEER_ID=dell /usr/bin/distributed-desktops peer --stdio"
```

4. Copier [client.json](client.json) sur le Dell et [hote.json](hote.json) sur l’Acer dans des fichiers de travail privés. Adapter les utilisateurs, chemins absolus des identités, interface et adresse. Sauvegarder avant remplacement. Depuis chaque poste avec le fichier correspondant nommé profil.json

```sh
distributed-desktops backup avant.json
distributed-desktops configure profil.json
distributed-desktops configure profil.json --apply
systemctl --user restart distributed-desktops.service
```

5. Dans les préférences de l’Acer, autoriser le partage des bureaux. Tester `distributed-desktops apps list acer` et `distributed-desktops workspaces list acer`. Le menu Ordinateurs permet de choisir un bureau. La recherche « calculatrice Acer » peut nécessiter une seconde saisie après chargement du catalogue.
6. Pour activer les bureaux, ajouter workspace.activate aux deux listes de droits et autoriser l’activation dans les préférences de l’Acer. Pour lancer une application, ajouter app.prepare aux deux listes. Réappliquer les profils. Sur un bureau de test, utiliser les valeurs de session, d’identifiant et de révision de la dernière liste.

```sh
distributed-desktops activate acer SESSION BUREAU REVISION
distributed-desktops launch acer org.gnome.Calculator.desktop
distributed-desktops status IDENTIFIANT_OPERATION
distributed-desktops launch acer steam.desktop --profile nvidia-prime
```

Pour Steam, fermer d’abord toute autre instance manuellement. Waypipe --xwls délègue le choix d’affichage à Xwayland-Satellite. Contrôler le GPU du jeu avec le HUD puis nvidia-smi. Ne pas modifier les options Proton existantes. L’audio et la manette nécessitent des essais distincts.

## Vues et réseau privé

Garder Remmina sur la dalle Acer pendant les essais Waypipe. Ne jamais diffuser cet écran en retour. Vérifier une source de test isolée avant tout essai vidéo. À défaut, rester en mode application. Après vérification seulement, ajouter view.open côté client et renseigner le même identifiant dans validated_source et les préférences. `distributed-desktops view acer moonlight SOURCE` ouvre le sélecteur officiel. Le mode remmina fonctionne de même. Vérifier la machine, la route et la source dans le client avant connexion. Prévoir un accès physique de secours et déconnecter depuis le client, sans quitter le jeu.

Moonlight Qt est détecté en Flatpak sur le poste inventorié. Sur un autre client avec Flathub configuré, utiliser `flatpak install --user flathub com.moonlight_stream.Moonlight`. Installer séparément [Sunshine](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) sur l’hôte selon sa version. Garder l’administration locale et UPnP désactivé. Suivre le [guide Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide) pour l’appairage manuel. Commencer en H.264 1080p60 à 25 Mbit/s sur câble, puis réduire à 720p60 ou 30. Aucune performance mesurée ici.

Pour un test privé distant, choisir explicitement une adresse et une interface de tunnel déjà opérationnelles, contrôler l’identité puis passer wan_enabled à true. Aucun basculement automatique. Le contrôle de route ne prouve ni le chiffrement du tunnel ni un trajet direct Tailscale. Vérifier séparément le trajet, le filtrage et le débit montant. Essayer 720p60 à 8–12 Mbit/s. Aucun accès public.

## Incidents

- HOST_KEY_CHANGED ou DENIED impose de vérifier l’empreinte, les deux profils et la commande forcée. Conserver les protections SSH.
- ROUTE_MISMATCH impose de relire la route et l’interface. HOST_OFFLINE appelle un contrôle de la liaison et du service SSH.
- STALE_WORKSPACE impose de relire les cartes. SESSION_LOCKED nécessite une intervention locale autorisée.
- CAPTURE_LOOP impose de suspendre la connexion et de revoir la source. MANUAL_DISCONNECT renvoie au client officiel.
- Pour diagnostiquer, utiliser `distributed-desktops diagnostics export` et consulter localement `distributed-desktops logs`. Pour retirer une cible, utiliser `distributed-desktops revoke acer` puis accomplir la révocation distante.

Le [contrat D-Bus](bus.xml) se vérifie contre dd.service.XML. [Licences](licences.txt) reprend les métadonnées RPM des briques locales. Les clients et leurs licences restent distribués par leurs éditeurs.
