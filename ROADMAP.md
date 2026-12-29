# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T01:35:28+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-29T01:07:12+01:00)
  - Accès GNOME bloqué ici. Reprendre sur Dell 0.12.6, tester glissement haut puis bas avec écran virtuel décalé et les boutons après récupération. Acer inchangé pour ce test.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-28T21:38:32+01:00)
  - Licence privée et UUID d’exemple. Reprendre après choix de licence compatible et d’identité stable, avec distribution du compagnon et revue du ZIP GNOME 51.
- [ ] **Correction fenêtres virtuelles et lancement 49520** (`IN_PROGRESS` — 2026-12-29T01:35:28+01:00)
  - Audit 0.12.6, corrections et essais Dell Acer
