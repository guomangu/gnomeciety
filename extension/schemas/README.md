# Réglages locaux

Les deux consentements sont désactivés par défaut. Valider avec `glib-compile-schemas --strict --dry-run .`. Compiler dans le paquet avec `glib-compile-schemas .` sans versionner le cache généré.

`hybrid-mode` désactivé par défaut mémorise l’affichage des bureaux LAN
autorisés. Ce réglage client n’accorde aucun droit sur l’hôte.

`overview-cards` est désactivé par défaut. `display-peers` conserve les accords locaux de connexion RDP par alias et adresse, sans identifiants de connexion. Révocation dans Écrans.

`game-fps` est un entier non signé, 60 par défaut. Le compagnon valide 60, 90 ou 120. `game-video` autorise la négociation H.264. Les deux paramètres sont lus au prochain lancement.

`remember-layout` active la mémorisation de la géométrie `saved-layout`. Les listes `rdp-send` et `rdp-receive` sont vides au départ et ne contiennent que les références des postes autorisés.

`corner-assist` active le survol de secours. Le réglage système `enable-hot-corners` garde la priorité.

Le réglage local `recover-titlebars` est actif par défaut. Il est modifiable dans Écrans pendant une extension du bureau.
