# Périmètre de confiance

La reprise facultative du clavier et de la souris exige un accord explicite par poste dans Options après un partage établi. Une réception programmée attend le pair sélectionné au-delà des 90 secondes du mode ponctuel. Elle autorise le contrôle de toute la session. Contrôler la clé et désactiver cette option avant toute réattribution de poste. Dès le premier partage, les jetons de restauration délivrés par InputCapture et RemoteDesktop sont conservés dans le cache privé du profil, y compris sans reprise automatique. Ne pas exporter ce cache. Les effacer dans Options après arrêt et révoquer les autorisations système avant toute réattribution. Les changements de focus, y compris vers un jeu ou Remmina, ne mettent plus fin au contrôle. Éviter toute boucle de contrôle distant et arrêter le partage avant de saisir des données sensibles. Les confirmations GNOME restent applicables.

Le [partage clavier et souris](docs/PARTAGE_ENTREES.md) accorde le contrôle complet de la session graphique. Le lancement depuis un pair LAN déjà autorisé à exécuter des applications peut désormais déclencher la réception sans validation supplémentaire dans l’extension. Il faut le droit app.prepare et deux clés gérées distinctes, contrôle et Waypipe, liées à la même adresse. Révoquer cet accès pour retirer ce privilège et supprimer les éventuels profils de reprise. Le pont exige une session active déverrouillée. Le compagnon revérifie le profil et les clés pendant la liaison. Les autorisations GNOME restent applicables. Les processus du même compte font partie du périmètre de confiance. Le moteur utilise un bus de session et une boucle réseau privée, sans accès au réseau physique. Ni la vidéo ni le presse-papiers ne sont demandés.

Le partage de fenêtre utilise un ticket de lancement à usage unique et requiert une sélection explicite sur le poste source. Le demandeur ne peut fournir ni identifiant PipeWire ni titre de fenêtre à capturer. Le portail peut proposer d’autres fenêtres que l’application demandée. Vérifier le choix avant de partager. Le flux ne comporte ni entrée distante ni son. En cas de doute, l’arrêter dans GNOME sur le poste source. Le profil RDP est une fonction distincte et peut donner le contrôle de la session.

Usage personnel entre deux comptes du même propriétaire. Le bus de session et ses applications locales sont de confiance. Une clé Waypipe permet potentiellement un shell complet. Ne jamais déléguer ce compte à un tiers. Séparer les clés et comparer l’empreinte de l’hôte par un canal indépendant. Une clé modifiée, inconnue ou expirée exige une vérification sur place. Ne jamais désactiver StrictHostKeyChecking. Aucun mot de passe ni clé privée dans le JSON.

La politique vérifie la route avant l’appel. Elle ne constitue pas un pare-feu et ne surveille pas en continu les flux des clients externes. Préserver les règles du poste et ne pas ouvrir de port public. Aucun consentement implicite à la capture. validated_source est une déclaration manuelle, pas une preuve matérielle. En cas de verrouillage, changement d’écran ou doute, déconnecter le client immédiatement et effacer cette valeur. L’extension ne peut pas suspendre une diffusion externe.

La révocation locale n’interrompt pas une session SSH déjà établie. Fermer les clients, retirer les deux clés dédiées sur l’hôte, retirer les droits du pair et révoquer son appairage dans Sunshine. Les tickets sont à usage unique pendant 60 secondes et visibles temporairement dans les arguments du processus auxiliaire. Ne pas partager les journaux bruts. Le rapport doctor exclut les adresses et les libellés personnels. Les sauvegardes de configuration restent privées.

Le premier appairage du RPM demande une clé Ed25519 dédiée et une comparaison d’empreinte sur le poste hôte. Le programme écrit une ligne limitée par adresse, commande forcée et restrict. Ne pas installer la même clé via ssh-copy-id. Ne jamais copier la clé privée vers l’autre poste. En cas d’interruption entre l’ajout de la ligne et l’écriture du profil, relancer la même commande ou retirer uniquement la ligne dédiée selon le [guide](docs/CONNEXION.md).

La version 0.6.0 distingue la clé du serveur, la clé de contrôle et une
clé Waypipe interactive. Les clés générées sont sans phrase secrète et
doivent rester sur le poste client. La clé Waypipe autorise un shell et les
transferts de ports depuis l’adresse acceptée. Réserver cette option à ses
propres machines de confiance. Une invitation arrivée par SSH ne vaut pas
consentement. Comparer les empreintes directement sur le poste émetteur.
Les changements de configuration et de clés ne constituent pas une
transaction unique. Après une interruption, contrôler les deux fichiers.
Une révocation ne ferme pas les sessions existantes.

Le droit de lancement s’applique au catalogue graphique du compte distant. Les fichiers desktop et programmes installés sur ce compte doivent être de confiance. Une session D-Bus dédiée ne confine pas les binaires. La demande d’écran n’accepte ni URI ni commande. L’Acer détermine la cible par la source SSH privée et conserve un accord révocable par alias et adresse. Révoquer cet accord avant de réattribuer un alias ou une adresse. N’utiliser que des profils Remmina locaux de confiance.
