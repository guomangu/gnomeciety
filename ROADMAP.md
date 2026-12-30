# Roadmap — gdm_replica

_Dernière mise à jour le 30 décembre 2026 · candidat privé 0.12.30_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Clavier et souris sans vidéo** (`BLOCKED`) · Réaliser la [recette physique](docs/PARTAGE_ENTREES.md) avec Lan Mouse 0.12.0 sur les deux postes, l’acceptation des portails et un clavier de secours. Vérifier la réception sans action dans le menu distant, le plan graphique, la sélection de la tuile, le retour par le bord opposé, la coupure avec une touche enfoncée et la récupération du profil après mise à jour, le passage dans la grille des applications et les dialogues de reprise après redémarrage des deux ordinateurs dans les deux ordres.

- [-] **Fenêtres existantes et RDP** (`BLOCKED`) · Reprendre avec les deux postes mis à jour, un utilisateur devant le portail de sélection et une cible RDP de test sans retour vidéo. Vérifier Steam actif, refus, partage, fermeture de la source et absence de deuxième instance. Les essais locaux utilisent une mire et une fiche fictive.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-30T00:03:17+01:00)
  - Réception avant mise à jour, moyenne 612 Mbit/s et pic 976 sur 1000. Reprendre après installation 0.12.16 sur le Dell et nouveau lancement en compatibilité accrue pour mesurer H.264, comparer la même scène et les cadences.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-30T01:00:59+01:00)
  - Aller-retour virtuel validé. Reprendre sur les trois sorties physiques avec échelle fractionnaire, après déploiement autorisé.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - ZIP et RPM du compagnon séparés. En attente de licence compatible, identité maîtrisée, dépôt d’assistance et revue humaine du code. Voir docs/AUDIT_PRODUCTION.md.
- [-] **Capture au clic, libération Super et réglages du jeu** (`BLOCKED` — 2026-12-30T01:00:59+01:00)
  - SDL reçoit les mouvements relatifs via Waypipe local. Reprendre en jeu distant avec la capture au clic, Super, Alt + Tab et recapture après changement de sortie.
- [-] **Adapter le jeu distant à la taille logique de la sortie isolée** (`BLOCKED` — 2026-12-30T00:44:15+01:00)
  - Le profil 0.12.21 suit la sortie vérifiée au lancement. Vérifier sur les deux postes la convergence de la racine X11 à 250 % et la définition réellement retenue par Proton.
