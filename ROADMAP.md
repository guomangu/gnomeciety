# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-30T00:18:02+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-30T00:03:17+01:00)
  - Réception avant mise à jour, moyenne 612 Mbit/s et pic 976 sur 1000. Reprendre après installation 0.12.16 sur le Dell et nouveau lancement en compatibilité accrue pour mesurer H.264, comparer la même scène et les cadences.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-30T00:03:17+01:00)
  - Dell chargé en 0.12.14. Reprendre après mise à jour 0.12.16 et reconnexion pour vérifier le déplacement physique entre sorties et le focus à 250 %.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Contrôle ZIP sans marqueurs de recette réussi. Reprendre avec licence compatible, UUID et identité D-Bus contrôlés, URL de support et distribution autonome du compagnon. Voir docs/PUBLICATION.md.
- [ ] **Capture au clic, libération Super et réglages du jeu** (`IN_PROGRESS` — 2026-12-30T00:18:02+01:00)
  - 0.12.16 reconnait KWin mais pointeur libre. Résoudre la capture et le placement sur une seule sortie, surveiller les passages au noir.
