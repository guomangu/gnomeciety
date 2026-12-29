# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-30T00:56:40+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-30T00:03:17+01:00)
  - Réception avant mise à jour, moyenne 612 Mbit/s et pic 976 sur 1000. Reprendre après installation 0.12.16 sur le Dell et nouveau lancement en compatibilité accrue pour mesurer H.264, comparer la même scène et les cadences.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-30T00:44:15+01:00)
  - Dernier essai physique en 0.12.16, racine X11 4800 × 2700 malgré Wayland 1920 × 1080. Reprendre après installation Dell 0.12.19 et reconnexion, contrôler le rendu et les six transferts avec le jeu réel.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Contrôle ZIP sans marqueurs de recette réussi. Reprendre avec licence compatible, UUID et identité D-Bus contrôlés, URL de support et distribution autonome du compagnon. Voir docs/PUBLICATION.md.
- [ ] **Capture au clic, libération Super et réglages du jeu** (`IN_PROGRESS` — 2026-12-30T00:48:23+01:00)
  - 0.12.19 chargée après reconnexion Dell, KWin confirmé et option active. Tester la rotation, Super et la recapture dans la nouvelle partie.
- [-] **Adapter le jeu distant à la taille logique de la sortie isolée** (`BLOCKED` — 2026-12-30T00:44:15+01:00)
  - 0.12.19 suspend le redimensionnement si X11 et Wayland divergent. Jeu fermé et vidéo 1920 × 1080 rétablie avec sauvegarde. Reprendre après validation souris et accord pour déployer sur l’Acer. Vérifier la resynchronisation de la racine et le format du jeu.
- [ ] **Confinement des bordures pendant les transitions de plein écran** (`IN_PROGRESS` — 2026-12-30T00:56:40+01:00)
  - Débordement signalé sur Dell 0.12.19 pendant le retour manuel. Couvrir les phases transitoires et les cadres en désaccord, sans bloquer un glissement utilisateur.
