# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T05:08:56+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T04:58:19+01:00)
  - Session graphique inaccessible ici. Sur le Dell 0.5.4, tester le retour via le menu après activation, l’annulation, le formulaire et Mon identité. Acer 0.5.2 compatible.
- [ ] **Assistant GNOME, accès Waypipe et bureaux hybrides** (`IN_PROGRESS` — 2026-12-28T05:08:56+01:00)
  - Menu de retour 0.5.4 confirmé. Appairage guidé, accès entrants, lancement explicite et association des fenêtres.
