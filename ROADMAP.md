# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T12:29:33+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T05:21:48+01:00)
  - Fenêtres hybrides et recherche simulées. Reprendre après lancement Waypipe et observation de la fenêtre, déplacement, GPU et sources isolées sur les deux machines. Ne pas activer la capture sans vérification.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T12:23:50+01:00)
  - Depuis le redémarrage, Netlink et GNOME indisponibles dans Codex. Reprendre sur Dell 0.6.1 avec le commutateur Mode bureau hybride et vérifier la lecture réelle puis la reprise de session. Aucun nouvel appairage requis.
- [ ] **Activités, accès Waypipe et écran étendu** (`IN_PROGRESS` — 2026-12-28T12:29:33+01:00)
  - Afficher les bureaux importés dans Activités. Expliquer DENIED et positionner le moniteur RDP du Dell.
