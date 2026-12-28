# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T03:27:37+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Parcours distribué GNOME et livraison locale** (`BLOCKED` — 2026-12-28T03:27:37+01:00)
  - Paquet 0.4.0 prêt. Attendre les résultats du contrôle réel Dell–Acer avant les essais Waypipe, activation de bureaux et capture isolée.
- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T03:27:37+01:00)
  - RPM 0.4.0, interface et assistant intégrés, 47 tests réussis. Affichage GTK interdit ici et aucun accès au poste Acer. Reprendre après make check-ui en session et procédure docs/CONNEXION.md sur les deux postes.
