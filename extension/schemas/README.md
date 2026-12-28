# Réglages locaux

Les deux consentements sont désactivés par défaut. Valider avec `glib-compile-schemas --strict --dry-run .`. Compiler dans le paquet avec `glib-compile-schemas .` sans versionner le cache généré.

`hybrid-mode` désactivé par défaut mémorise l’affichage des bureaux LAN
autorisés. Ce réglage client n’accorde aucun droit sur l’hôte.

`overview-cards` est désactivé par défaut. `display-peers` conserve les accords locaux de connexion RDP par alias et adresse, sans identifiants de connexion. Révocation dans Écrans.
