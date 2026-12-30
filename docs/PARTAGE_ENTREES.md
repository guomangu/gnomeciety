# Une souris et un clavier pour le Dell et l’Acer

Audit de faisabilité du 30 décembre 2026 · GNOME Wayland · proposition non activée

## Décision

Oui, avec l’écran physique de l’Acer visible et sa session locale ouverte. Le Dell garde la souris et le clavier branchés. En franchissant un bord extérieur choisi, le pointeur apparaît sur l’Acer et les touches suivent le pointeur. Le bord opposé rend la main au Dell. Les deux bureaux, leurs applications et leurs espaces de travail restent indépendants. Aucun transfert de fenêtre, son, image, fichier ou presse-papiers. Steam reste ouvert sur l’Acer. Aucun encodage vidéo ni ajustement de la taille des fenêtres n’est nécessaire.

Sur cette installation, vérifier d’abord ce qu’affiche la dalle Acer. Si Remmina y affiche le Dell en plein écran, le minimiser ou passer à un bureau Acer où l’application locale est visible avant d’armer le partage. Une saisie renvoyée dans Remmina pourrait sinon repartir au Dell. Ne pas changer de bureau automatiquement. La fonction existante Bureaux peut aider à préparer la dalle.

## Preuves et inconnues

Le Dell exécute GNOME Shell et Mutter 51.2 avec xdg-desktop-portal 1.22.2, le portail GNOME 51.0 et libei 1.6.0. La lecture du bus de la session a confirmé InputCapture v2 (capacités 15), RemoteDesktop v2 (périphériques 7), ConnectToEIS sur les deux interfaces et les méthodes de gestion des bords. Ces masques incluent clavier et pointeur. Aucune demande de saisie n’a été ouverte. Les autorisations effectives, la position disponible côté récepteur et le comportement des raccourcis restent à éprouver. Aucun contrôle de l’Acer effectué. Le RPM lan-mouse est absent du Dell.

Reproduire sur chaque poste dans sa session graphique, sans ouvrir de session de contrôle.

```sh
for interface in InputCapture RemoteDesktop
do
    busctl --user --auto-start=no introspect org.freedesktop.portal.Desktop \
        /org/freedesktop/portal/desktop "org.freedesktop.portal.$interface"
done
```

Vérifier surtout InputCapture sur le Dell et RemoteDesktop sur l’Acer. Le nom RemoteDesktop désigne ici une interface permettant la saisie seule. Exclure toute demande ScreenCast. L’essai échoue si un écran doit être transmis.

## Choix du moteur

| Solution | Intérêt | Condition de décision |
| --- | --- | --- |
| [Lan Mouse 0.12.0](https://github.com/feschber/lan-mouse/releases/tag/v0.12.0) | Premier essai conseillé sur les deux postes. Le [projet](https://github.com/feschber/lan-mouse) documente GNOME Wayland, libei et DTLS. | Vérifier l’identité des pairs dans les deux sens, le retour au bord, le comportement après perte de liaison et le pilotage depuis le compagnon. Ne pas supposer que la confiance SSH couvre ce canal indépendant. |
| Compagnon existant et libei | Option si le prototype échoue sur l’intégration, la politique réseau ou les écrans mixtes. Réutiliser l’identité SSH et un canal persistant dédié. | Développement supplémentaire pour négocier les périphériques, traiter les événements, surveiller la liaison et libérer les touches. Mesurer le délai sur le réseau réel. |
| Extension Shell seule | Adaptée au menu et aux indicateurs de destination. | Écarter le traitement des frappes et le réseau du processus Shell. Les barrières du jeu ne constituent pas une implémentation du contrôle distant. |

## Intégration proposée dans Ordinateurs

1. Dans le profil d’un pair, choisir un écran Dell et un côté extérieur, par exemple à droite si l’Acer est physiquement à droite. Détecter les sorties réellement présentes. Ne coder ni nom de machine, ni numéro d’écran, ni définition. Suspendre le profil si la sortie devient ambiguë.
2. Ajouter une action **Partager souris et clavier** désactivée par défaut. Le compagnon vérifie le pair et sollicite une autorisation distincte sur l’Acer. Les droits actuels de lancement et de visionnage ne suffisent pas. Un seul destinataire actif. Afficher la destination sur les deux postes, sans journaliser les touches.
3. Le Dell arme la bordure seulement après confirmation de l’Acer. En dehors du bord, la saisie reste locale. Au franchissement, une indication persistante signale que le clavier agit sur l’Acer. Conserver un arrêt accessible sur chaque machine.
4. Empêcher une bascule pendant un glisser-déposer, une touche maintenue, l’aperçu, un jeu capturant la souris ou une session distante susceptible de réinjecter les frappes. Réserver les coins actifs de `extension/corner.js`. Suspendre le partage pendant la capture relative de `extension/gamePointer.js`. Ne pas promettre le pilotage de la caméra d’un jeu avec cette fonction.

## Si un moteur spécifique devient nécessaire

Sur le Dell, utiliser [InputCapture v2](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.InputCapture.html) avec les capacités clavier et souris, GetZones et SetPointerBarriers. Contrôler les barrières refusées. À ZonesChanged, invalider le trajet actif et recalculer les segments exposés en soustrayant les bords communs aux moniteurs. Sur l’Acer, demander les deux périphériques via [RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) et vérifier les capacités réellement accordées. Utiliser les connexions EIS locales via [libei](https://libinput.pages.freedesktop.org/libei/api/group__libei-sender.html). Les descripteurs restent sur leur hôte. Transporter les événements sur un flux authentifié, sans appel SSH par mouvement.

Pour une traversée horizontale, conserver la fraction de hauteur du segment franchi dans les coordonnées logiques. À mi-hauteur d’un écran paysage, viser la mi-hauteur du portrait, même avec des origines négatives et des échelles différentes. Inverser les axes pour un passage vertical. Utiliser une petite marge intérieure avant de réarmer le retour. Le point critique est la connaissance de la position réelle côté Acer. Un cumul de mouvements relatifs peut dériver avec l’accélération, les contraintes ou la souris physique. Vérifier la disponibilité de régions absolues ou d’un retour de position autorisé. Si le retour par bord manque de fiabilité, conserver la bascule manuelle et refuser le mode automatique.

Associer chaque bascule à une génération de liaison et à l’identifiant d’activation du portail. Ignorer les retards des anciennes sessions. À la sortie, relâcher les touches et boutons sur l’Acer, appeler Release sur le Dell pour cette activation et rétablir le pointeur légèrement dans le bureau local. Prévoir une surveillance indépendante sur chaque poste. En cas de coupure, de verrouillage, de veille, de révocation ou de fermeture de l’extension, chacun doit arrêter la session sans attendre l’autre. Désarmer avant reconnexion. Ne jamais rejouer les entrées en attente.

## Recette avant adoption

- Tester en présence des deux personnes ou avec accès physique aux deux claviers, dans deux éditeurs vides. Vérifier le refus de permission, le mauvais pair et une connexion non sollicitée. Aucun transfert avant accord. Vérifier un mécanisme local d’échappement même quand la capture intercepte les raccourcis usuels.
- Effectuer 50 allers-retours avec une dalle portrait, des échelles différentes et deux sorties Dell. Aucun passage sur la jonction interne. Débrancher puis rebrancher une sortie. Vérifier coins, molette, clic droit, accents, AltGr et touches répétées. Le clavier doit agir sur un seul poste.
- Couper le réseau avec Maj puis un bouton maintenu, quitter le moteur, verrouiller chaque poste et désactiver l’extension. Objectif proposé de récupération locale en moins d’une seconde après perte de liaison, sans touche bloquée, saisie différée ou reprise silencieuse.
- Contrôler les conflits avec Remmina, le menu Activités et le plein écran isolé. Confirmer l’absence de flux vidéo, de reconnexion automatique et de contenu de saisie dans les journaux. Toute impossibilité de sortir de la capture bloque la diffusion.

Ces critères sont proposés pour la recette physique. Aucun transfert de saisie entre les deux machines n’a été testé dans cet audit.
