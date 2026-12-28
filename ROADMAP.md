# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T00:17:33+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-29T00:07:33+01:00)
  - Le Dell exposait la 0.12.0. Session graphique, transport et privilèges indisponibles ici. Reprendre après installation 0.12.2 sur les deux postes avec doctor --bridge, waypipe-check acer, survol du moniteur externe et lancement depuis le catalogue selon docs/ASSISTANT.md.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-28T21:38:32+01:00)
  - Licence privée et UUID d’exemple. Reprendre après choix de licence compatible et d’identité stable, avec distribution du compagnon et revue du ZIP GNOME 51.
- [ ] **Commandes des fenêtres et Steam déjà ouvert** (`IN_PROGRESS` — 2026-12-29T00:17:33+01:00)
  - Vérifier la gestion du moniteur virtuel et traiter le lancement du jeu depuis le catalogue quand Steam tourne.
