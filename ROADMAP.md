# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T12:36:17+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T05:21:48+01:00)
  - Fenêtres hybrides et recherche simulées. Reprendre après lancement Waypipe et observation de la fenêtre, déplacement, GPU et sources isolées sur les deux machines. Ne pas activer la capture sans vérification.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T12:36:17+01:00)
  - Accès graphique et sockets refusés ici. Reprendre avec Dell 0.7.0, vérifier Activités, Remmina en mode étendu et Tester Waypipe.
- [ ] **Audit UX et simplification des parcours** (`IN_PROGRESS` — 2026-12-28T12:36:17+01:00)
  - Rendre les tâches fréquentes visibles et guider la résolution des erreurs sans perdre les fonctions avancées.
