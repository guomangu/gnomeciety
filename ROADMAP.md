# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-28T03:23:43+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Parcours distribué GNOME et livraison locale** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Session Dell et bus privé avec simulation validés. Profil Acer absent. Reprendre avec profils de contrôle et empreintes vérifiées sur les deux postes puis confirmer SSH, Waypipe et source de capture autorisée.
- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-28T03:09:52+01:00)
  - La recette critique sur Acer manque. Reprendre après observation des fenêtres Waypipe, du GPU et des sources capturables pour valider les associations, le contrôle et les flux.
- [ ] **Interface GNOME et premier contrôle Dell Acer** (`IN_PROGRESS` — 2026-12-28T03:23:43+01:00)
  - Gestion graphique des hôtes et diagnostic, procédure de configuration en lecture seule et tests simulés.
