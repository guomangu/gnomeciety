# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T21:29:24+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Bus système et session graphique inaccessibles ici. Vérifier display-access sur Acer, profil Remmina, connexion sans intervention et délais du service de configuration système sur Dell.
- [ ] **Reconnexion RDP, disposition et parcours public** (`IN_PROGRESS` — 2026-12-28T21:29:24+01:00)
  - Gérer les changements de mot de passe, restaurer la disposition et simplifier le premier lancement.
