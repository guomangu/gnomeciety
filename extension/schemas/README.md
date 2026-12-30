# Réglages locaux

`input-presets` stocke des triplets identifiant, rôle ou bord, empreinte du profil. `input-startup` désigne une seule empreinte ou une chaîne vide par défaut. Ces clés ne contiennent ni clé privée ni jeton du portail. La seule présence d’un jeton ne sélectionne jamais le démarrage. Une configuration existante est conservée lors de la mise à jour.

Les deux consentements sont désactivés par défaut. Valider avec `glib-compile-schemas --strict --dry-run .`. Compiler dans le paquet avec `glib-compile-schemas .` sans versionner le cache généré.

La clé `hybrid-mode` est retirée. La lecture automatique des bureaux LAN autorisés est intégrée au menu de chaque poste. Elle n’accorde aucun droit sur l’hôte.

`overview-cards` est désactivé par défaut. `display-peers` conserve les accords locaux de connexion RDP par alias et adresse, sans identifiants de connexion. Révocation dans Écrans.

`game-fps` est un entier non signé, 60 par défaut. Le compagnon valide 60, 90 ou 120 au prochain lancement. La demande H.264 est systématique dans les deux modes. La clé `game-video` a été retirée.

`restore-sessions` est actif par défaut et suspend les relances Waypipe et RDP lorsqu’il est désactivé. `restore-displays` contient des triplets identifiant du poste, empreinte et identifiant de session. `remember-layout` active la mémoire des dispositions. `layout-history` conserve au plus 32 profils JSON de sorties actives. `saved-layout` reste le format simple de placement sans reprise multi-postes. Les listes `rdp-send` et `rdp-receive` sont vides au départ et ne contiennent que les références des postes autorisés.

`corner-assist` active le survol de secours. Le réglage système `enable-hot-corners` garde la priorité.

Le réglage local `recover-titlebars` est actif par défaut. Dans **Écrans → Garder les fenêtres sur un seul écran**, il commande l’ajustement différé des fenêtres flottantes aux sorties physiques et virtuelles. Le nom de la clé conserve le choix enregistré lors d’une mise à jour.

Les options locales `game-pointer` (poste local) et `sync-game-display` (PC de jeu) sont désactivées par défaut. En plein écran isolé, `game-pointer` active la capture au clic et la libération par Super. En mode direct, `release-game-pointer` libère le pointeur et désactive l’option avec Super + Maj + F11. Ces clés ne sont pas des permissions distantes.
