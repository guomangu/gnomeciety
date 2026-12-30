# Guide des postes et dépannage

[Redémarrage du seul poste distant](ASSISTANT.md#redémarrage-du-seul-poste-distant)

[Codex et les facteurs d’échelle](ASSISTANT.md#codex-sur-un-bureau-à-échelles-différentes)

[Retrait, O-Tiling et position de la barre virtuelle](ASSISTANT.md#fermer-un-écran-virtuel)

[Reprise des écrans et des applications par ordinateur](ASSISTANT.md#reprise-multi-postes)

[Passage du clavier et de la souris entre deux écrans physiques](PARTAGE_ENTREES.md)

[Audit de production 0.12.21 et protocole de validation](AUDIT_PRODUCTION.md)
[Contrôle du ZIP et critères de diffusion GNOME](PUBLICATION.md)

[Choisir entre Normal · Waypipe et Compatibilité accrue · plein écran isolé sans MangoHud](ASSISTANT.md#bureau-isolé-par-application)

[Débordement X11 du jeu isolé](ASSISTANT.md#débordement-du-jeu-dans-le-bureau-isolé)

[Capture au clic, libération Windows et réglages du jeu](ASSISTANT.md#caméra-en-plein-écran-isolé)

[Revue GNOME et Fedora](AUDIT_UX.md#revue-gnome-et-fedora) · [Une fenêtre visible sur plusieurs bureaux](ASSISTANT.md#une-fenêtre-visible-sur-plusieurs-bureaux)

[Plein écran de Borderlands 2 sur un seul moniteur et ajustement de Codex](ASSISTANT.md#plein-écran-sur-un-seul-moniteur)

[Version active, coin supérieur gauche et lancement de Borderlands 2](ASSISTANT.md#vérifier-le-shell-et-lancer-borderlands-2)

[Redimensionnement des fenêtres Waypipe](ASSISTANT.md#fenêtres-waypipe-sur-plusieurs-écrans)

[Reconnexion RDP et disposition](ASSISTANT.md#reconnexion-automatique) · [Recette du menu](AUDIT_UX.md)

[Assistant GNOME, mise à jour et premier lancement Waypipe](ASSISTANT.md)

## Premier essai

Suivre le [guide Dell et Acer](CONNEXION.md) pour installer le RPM, vérifier les empreintes et appairer les postes en lecture seule. Les exemples [client](client.json) et [hôte](hote.json) décrivent le schéma pour une configuration manuelle. La commande configure --apply remplace le document entier. Préférer l’éditeur graphique pour une modification ciblée.

## Étendre les droits après la recette

Suivre le [guide de bascule et de retour](BASCULE.md) pour obtenir un aperçu, mettre à jour les deux postes, autoriser uniquement le changement de bureau et le tester. Le lancement nécessite app.prepare sur les deux postes et une identité SSH Waypipe interactive séparée. Cette dernière peut donner un shell complet. Lire les [limites](../SECURITY.md) avant de poursuivre. Utiliser les valeurs de session, de bureau et de révision de la dernière liste.

```sh
distributed-desktops launch acer org.gnome.Calculator.desktop
distributed-desktops status IDENTIFIANT_OPERATION
distributed-desktops launch acer steam.desktop --profile nvidia-prime
```

Pour Steam, fermer d’abord toute autre instance manuellement. Waypipe --xwls délègue le choix d’affichage à Xwayland-Satellite. Contrôler le GPU du jeu avec nvidia-smi. Le mode Compatibilité accrue désactive MangoHud. Ne pas modifier les options Proton existantes. L’audio et la manette nécessitent des essais distincts.

## Vues et réseau privé

Garder Remmina sur la dalle Acer pendant les essais Waypipe. Ne jamais diffuser cet écran en retour. Vérifier une source de test isolée avant tout essai vidéo. À défaut, rester en mode application. Après vérification seulement, ajouter view.open côté client et renseigner le même identifiant dans validated_source et les préférences. `distributed-desktops view acer moonlight SOURCE` ouvre le sélecteur officiel. Le mode remmina de la CLI fonctionne de même. Le bouton Moonlight a été retiré du menu GNOME. Le bouton [Voir · Remmina et le partage de fenêtre](ASSISTANT.md#fenêtre-déjà-ouverte-sur-le-poste-distant) suivent un parcours distinct. Vérifier la machine, la route et la source dans le client avant connexion. Prévoir un accès physique de secours et déconnecter depuis le client, sans quitter le jeu.

Moonlight Qt est détecté en Flatpak sur le poste inventorié. Sur un autre client avec Flathub configuré, utiliser `flatpak install --user flathub com.moonlight_stream.Moonlight`. Installer séparément [Sunshine](https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html) sur l’hôte selon sa version. Garder l’administration locale et UPnP désactivé. Suivre le [guide Moonlight](https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide) pour l’appairage manuel. Commencer en H.264 1080p60 à 25 Mbit/s sur câble, puis réduire à 720p60 ou 30. Aucune performance mesurée ici.

Pour un test privé distant, choisir explicitement une adresse et une interface de tunnel déjà opérationnelles, contrôler l’identité puis passer wan_enabled à true. Aucun basculement automatique. Le contrôle de route ne prouve ni le chiffrement du tunnel ni un trajet direct Tailscale. Vérifier séparément le trajet, le filtrage et le débit montant. Essayer 720p60 à 8–12 Mbit/s. Aucun accès public.

## Incidents

- HOST_KEY_CHANGED ou DENIED impose de vérifier l’empreinte, les deux profils et la commande forcée. Conserver les protections SSH.
- ROUTE_MISMATCH impose de relire la route et l’interface. HOST_OFFLINE appelle un contrôle de la liaison et du service SSH.
- STALE_WORKSPACE impose de relire les cartes. SESSION_LOCKED nécessite une intervention locale autorisée.
- CAPTURE_LOOP impose de suspendre la connexion et de revoir la source. MANUAL_DISCONNECT renvoie au client officiel.
- Pour diagnostiquer, utiliser `distributed-desktops diagnostics export` et consulter localement `distributed-desktops logs`. Pour retirer une cible, utiliser `distributed-desktops revoke acer` puis accomplir la révocation distante.

Le [contrat D-Bus](bus.xml) se vérifie contre dd.service.XML. [Licences](licences.txt) reprend les métadonnées RPM des briques locales. Les clients et leurs licences restent distribués par leurs éditeurs.

Pour le placement de l’écran RDP et la distinction entre bureaux et écrans, suivre [l’assistant](ASSISTANT.md). Le signal SearchLaunchFailed du contrat transmet uniquement un code.

[L’audit UX](AUDIT_UX.md) rassemble les parcours corrigés, les limites et la recette visuelle.

Pour déplacer une fenêtre ou étendre le Dell vers l’Acer, suivre la section **Depuis le menu Ordinateurs en haut à droite** du [guide](ASSISTANT.md). Le partage est hébergé sur le Dell.

[Étendre en un clic](ASSISTANT.md#étendre-en-un-clic) décrit la première autorisation sur l’Acer et les connexions suivantes.

La [recette de jeu sur câble](ASSISTANT.md#jouer-sur-le-câble-ethernet) décrit la comparaison du débit et des saccades. Le même guide détaille l’autorisation automatique RDP sur le poste qui affiche le bureau.
