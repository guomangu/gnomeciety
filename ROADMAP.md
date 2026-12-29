# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T23:53:50+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Dell 0.12.11. Reprendre après installation 0.12.14 et reconnexion pour tester une application distante isolée, le changement de moniteur et le focus à 250 %.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Contrôle ZIP sans marqueurs de recette réussi. Reprendre avec licence compatible, UUID et identité D-Bus contrôlés, URL de support et distribution autonome du compagnon. Voir docs/PUBLICATION.md.
- [-] **Capture au clic, libération Super et réglages du jeu** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Clavier Bluetooth confirmé en partie. Dell 0.12.11, KWin reste déverrouillé. Reprendre après installation 0.12.14 et reconnexion pour tester clic, caméra, Super, sensibilité et PhysX en partie.
- [ ] **Deux lancements par application, normal et sans échec** (`IN_PROGRESS` — 2026-12-29T23:53:50+01:00)
  - Conserver Waypipe normal et généraliser le plein écran isolé sans MangoHud.
