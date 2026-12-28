# Compagnon utilisateur

`core.py` gère le catalogue Gio, les autorisations, les requêtes et la simulation.
`backend.py` applique les contrôles de transport et sélectionne les adaptateurs.
Le catalogue décrit les applications visibles. Seules celles disposant d’un adaptateur
peuvent être lancées. Les autorisations absentes sont refusées.

## État local

- Configuration JSON v1 dans `$XDG_CONFIG_HOME/distributed-desktops/config.json`
  (par défaut `~/.config`). Écriture par remplacement atomique, fichier privé.
  Une version inconnue bloque la lecture et l’écriture. Aucune migration automatique.
- `hosts` associe chaque identifiant aux options sortantes. `peer_permissions`
  associe chaque valeur de `DD_PEER_ID` imposée côté hôte à ses opérations entrantes.
  Révoquer une cible sortante ne retire pas sa clé du serveur distant.
- SQLite v1 dans `$XDG_RUNTIME_DIR/distributed-desktops/state.sqlite`, repli sous
  `$XDG_CACHE_HOME` ou `~/.cache`. Utiliser le même environnement XDG pour le pair
  et l’auxiliaire Waypipe. La disparition de ce répertoire invalide tickets et historique.
  Le premier accès initialise les tables. Les accès purgent les tickets de 60 secondes
  et les réservations de 10 minutes expirés. Une réservation sans réponse interdit la
  répétition. Un ticket est consommé avant lancement, même en cas d’échec ultérieur.
- `DD_SIMULATE=1` emploie deux profils fictifs et une base séparée `demo.sqlite`.
  Pour isoler les essais, fournir des répertoires XDG temporaires privés. Vérifier
  depuis la racine avec `python3 -m unittest discover -s tests`.
