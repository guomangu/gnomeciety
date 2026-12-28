# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T03:53:32+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Parcours distribué GNOME et livraison locale** (`BLOCKED` — 2026-12-28T03:53:32+01:00)
  - Lecture réelle réussie, deux bureaux sur Acer. Version 0.5.0 validée hors ligne. Reprise après déploiement et consentement explicite sur les postes pour une activation observée puis retour, selon docs/BASCULE.md.
- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T03:53:32+01:00)
  - Pont Acer et lecture validés après reconnexion. Reste la recette visuelle du menu 0.5.0 en session GNOME avec affichage accessible et check-ui.
