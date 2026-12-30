# Roadmap — gdm_replica

_Dernière mise à jour : 2026-12-30T17:13:03+01:00_

Cette page contient uniquement les objectifs ouverts. L'historique détaillé se consulte dans Git.

- [-] **Portage Rust du compagnon** (`BLOCKED` — 2026-12-28T03:21:46+01:00)
  - Politique SSH et diagnostic Rust 0.3.0 livrés. Les sources Fedora de zbus et tracing manquent de dépendances indirectes dont async-trait et tracing-attributes. Reprendre le service avec registre accessible ou ensemble hors ligne résolu.
- [-] **Intégration avancée et supervision** (`BLOCKED` — 2026-12-30T00:03:17+01:00)
  - Réception avant mise à jour, moyenne 612 Mbit/s et pic 976 sur 1000. Reprendre après installation 0.12.16 sur le Dell et nouveau lancement en compatibilité accrue pour mesurer H.264, comparer la même scène et les cadences.
- [-] **Interface GNOME et premier contrôle Dell Acer** (`BLOCKED` — 2026-12-30T01:00:59+01:00)
  - 0.12.19 sur Dell, débordement même à l’arrêt. Après installation 0.12.20 et reconnexion, valider le placement initial puis les transferts physiques avec le jeu et les trois sorties. Vérifier si X11 rejoint le mode Wayland.
- [-] **Publication GNOME Extensions** (`BLOCKED` — 2026-12-29T23:39:54+01:00)
  - Contrôle ZIP sans marqueurs de recette réussi. Reprendre avec licence compatible, UUID et identité D-Bus contrôlés, URL de support et distribution autonome du compagnon. Voir docs/PUBLICATION.md.
- [-] **Capture au clic, libération Super et réglages du jeu** (`BLOCKED` — 2026-12-30T06:34:40+01:00)
  - 0.12.33 testée en laboratoire. Installation système impossible dans le bac à sable. Reprendre après mise à jour et réouverture GNOME sur les deux postes, confirmer 360°, Super, recapture et sensibilité sous Proton.
- [-] **Adapter le jeu distant à la taille logique de la sortie isolée** (`BLOCKED` — 2026-12-30T00:44:15+01:00)
  - 0.12.19 suspend le redimensionnement si X11 et Wayland divergent. Jeu fermé et vidéo 1920 × 1080 rétablie avec sauvegarde. Reprendre après validation souris et accord pour déployer sur l’Acer. Vérifier la resynchronisation de la racine et le format du jeu.
- [-] **Clavier et souris sans vidéo** (`BLOCKED` — 2026-12-30T05:47:49+01:00)
  - Réaliser la [recette physique](docs/PARTAGE_ENTREES.md) avec Lan Mouse 0.12.0 sur les deux postes, l’acceptation des portails et un clavier de secours. Vérifier la réception sans action dans le menu distant, le plan graphique, la sélection de la tuile, le retour par le bord opposé, la coupure avec une touche enfoncée et la récupération du profil après mise à jour, le passage dans la grille des applications et les dialogues de reprise après redémarrage des deux ordinateurs dans les deux ordres.
- [-] **Fenêtres existantes et RDP** (`BLOCKED` — 2026-12-30T05:47:49+01:00)
  - Reprendre avec les deux postes mis à jour, un utilisateur devant le portail de sélection et une cible RDP de test sans retour vidéo. Vérifier Steam actif, refus, partage, fermeture de la source et absence de deuxième instance. Les essais locaux utilisent une mire et une fiche fictive.
- [-] **Arrêt GNOME pendant l’extension d’écran RDP** (`BLOCKED` — 2026-12-30T06:43:24+01:00)
  - Correction 0.12.34 intégrée, trois cycles avec sièges EIS et écran PipeWire réussis. Installation système indisponible ici. Reprendre après mise à jour et réouverture de session, travail sauvegardé, pour valider la connexion Remmina Dell vers Acer depuis le menu et la reprise après déconnexion.
- [-] **Reprise automatique multi-postes des applications, écrans et entrées** (`BLOCKED` — 2026-12-30T12:06:23+01:00)
  - 0.12.35 intégrée et vérifiée en GNOME privé. RPM non installé, Dell encore en 0.12.34. Reprendre la recette réelle de docs/ASSISTANT.md après mise à jour et reconnexion des machines, redémarrages alternés, contrôle Remmina multi-client et Waypipe en jeu.
- [-] **Corriger la migration O-Tiling et tracer les assertions Mutter en configuration Dell** (`BLOCKED` — 2026-12-30T13:05:53+01:00)
  - 0.12.37 et correctif séparé Mutter 51.2-1.fc45.dd1 intégrés et validés en Shell privé. Sur le banc, 12 assertions puis 0 et quatre connexions avec barre en haut. Charge de compilation identifiée. Le Dell charge toujours 0.12.36 et Mutter Fedora. Reprendre sur Dell et Acer après installation de test hors session, vérifier les échelles mixtes, les bureaux, les diagnostics de rendu et de destruction des acteurs. Voir STATUS.md.
- [-] **Reprise réelle des entrées après démarrage décalé et stabilité de Codex au changement de sortie** (`BLOCKED` — 2026-12-30T16:25:14+01:00)
  - Banc supervisé validé, CPU mesuré, contenu ChatGPT réduit et noir reproduit en XWayland et stable en Wayland. Reprendre la vérification physique sans interruption des utilisateurs après installation des deux RPM Ordinateurs identiques et réouverture native de ChatGPT.
- [-] **Fiabiliser la vue d’ensemble ouverte depuis les écrans secondaires** (`BLOCKED` — 2026-12-30T16:31:48+01:00)
  - Défaut reproduit avec V-Shell isolé et bureaux sur le principal. Commandes de synchronisation et survol testées en Shell privé, quatre fenêtres inchangées et miniatures exactes. Le RPM 0.12.38 reste non installé. Reprendre sur Dell et Acer en bureaux dynamiques après mise à jour et choix explicite du basculement global.
- [-] **Reconnexion après redémarrage du seul poste distant** (`BLOCKED` — 2026-12-30T17:13:03+01:00)
  - 0.12.39 intégrée, reprise vérifiée en laboratoire avec émetteur continu. Paquet non déployé. Sur le Dell la liaison écran avait disparu. Reprendre après mise à jour des deux postes, une extension manuelle et vérification du profil Remmina. Redémarrer uniquement l’Acer et valider séparément chaque mode. Voir STATUS.md.
