# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T04:56:15+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T04:51:20+01:00)
  - Affichage et socket indisponibles dans Codex. Vérifier Mon identité et édition du profil sans Waypipe sur Dell 0.5.3, make check-ui et make check-session.
- [ ] **Retour au bureau précédent dans le menu GNOME** (`IN_PROGRESS` — 2026-12-28T04:56:15+01:00)
  - Proposer un retour confirmé vers la même identité de bureau après une bascule vérifiée.
