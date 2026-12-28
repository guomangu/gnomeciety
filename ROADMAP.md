# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T04:49:27+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Parcours distribué GNOME et livraison locale** (`BLOCKED` — 2026-12-28T04:22:49+01:00)
  - 0.5.1 a demandé le bureau déjà actif. Reprendre après installation des deux RPM 0.5.2 avec le rapport make essai-acer. Session GNOME inaccessible ici.
- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-28T04:22:49+01:00)
  - Mon identité livrée en 0.5.2. Reprendre avec affichage GNOME pour vérifier les valeurs et boutons de copie, make check-ui et make check-session. Socket interdit dans Codex.
- [ ] **Validation du formulaire GNOME** (`IN_PROGRESS` — 2026-12-28T04:49:27+01:00)
  - Distinguer les erreurs par champ et laisser Waypipe facultatif pour les bureaux.
