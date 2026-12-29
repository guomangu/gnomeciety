# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T02:10:03+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-29T01:44:19+01:00)
  - RPM 0.12.7 construit. Élévation locale indisponible, session de jeu à préserver. Après installation sur les deux postes et reconnexion, retester le lancement depuis le menu et le placement RDP avec O-Tiling.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-28T21:38:32+01:00)
  - Licence privée et UUID d’exemple. Reprendre après choix de licence compatible et d’identité stable, avec distribution du compagnon et revue du ZIP GNOME 51.
- [ ] **Intégration des profils jeu et écrans mixtes 0.12.8** (`IN_PROGRESS` — 2026-12-29T02:10:03+01:00)
  - Modes 49520, test temporaire réversible de la dalle, ajustement Codex, exceptions ciblées sans Smart Gaps.
