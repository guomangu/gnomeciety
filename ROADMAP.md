# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T00:00:28+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T22:55:16+01:00)
  - Bus et session GNOME inaccessibles ici. Reprendre sur le Dell en 0.12.1 avec la mention O-Tiling sur une fenêtre de test, puis les autres contrôles de docs/AUDIT_UX.md. Ne pas provoquer de clignotement.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-28T21:38:32+01:00)
  - Licence privée et UUID d’exemple. Reprendre après choix de licence compatible et d’identité stable, avec distribution du compagnon et revue du ZIP GNOME 51.
- [ ] **Session GNOME et lancement Borderlands 2** (`IN_PROGRESS` — 2026-12-29T00:00:28+01:00)
  - Diagnostiquer la version active, la gestion du coin actif et le démarrage Steam du jeu.
