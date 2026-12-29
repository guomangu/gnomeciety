# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-29T23:32:53+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T21:05:17+01:00)
  - Pas de partie visible ni de mesures Acer ici. Comparer 60 et 120 i/s, débit et temps de trame avec le même jeu après installation 0.10.0 sur les deux postes.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-29T23:13:07+01:00)
  - Dell 0.12.11 installé, mode isolé et image confirmés. Reprendre lors d’une partie pour vérifier le déplacement vers la dalle à 250 % et le retour de focus.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-28T21:38:32+01:00)
  - Licence privée et UUID d’exemple. Reprendre après choix de licence compatible et d’identité stable, avec distribution du compagnon et revue du ZIP GNOME 51.
- [-] **Capture au clic, libération Super et réglages du jeu** (`BLOCKED` — 2026-12-29T23:32:53+01:00)
  - Code et paquet 0.12.13 vérifiés, réglages appliqués. Reprendre après installation sur le Dell et reconnexion pour valider caméra et clavier en partie.
- [ ] **Bureaux isolés pour toutes les applications et extension générique** (`IN_PROGRESS` — 2026-12-29T23:32:53+01:00)
  - Généraliser le mode isolé et supprimer les dépendances aux postes de recette.
