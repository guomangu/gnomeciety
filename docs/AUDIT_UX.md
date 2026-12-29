# Audit des parcours GNOME · 0.12.6

## Diagnostic Dell → Acer du 29 décembre 2026

Référence main `6aefd9a`, RPM et Shell Dell 0.12.6. Les 266 tests de `python3 -m unittest discover -s tests` passent. Les cas ci-dessous restent à couvrir. La revue QA porte sur le code et les sondes, GNOME refuse GetWindows et la visibilité de Steam a été confirmée par l’utilisateur.

### P1 · Une fenêtre trop haute échappe au contrôle

Mutter rapporte DP-6 en (0, 0) et Meta-0 en (1920, 312), 1366 × 768, tous deux à 100 %. Le bord inférieur est commun à y = 1080. Le panneau interne à 250 % ne participe pas au cas reproduit. O-Tiling est actif et le pont rapporte delegated=true. L’ajustement des fenêtres importées est donc suspendu (extension/importedWindows.js). La récupération des titres reste distincte et activée.

Reproduction sur la fonction réelle, sans déplacer de fenêtre, depuis la racine du projet.

```sh
node --input-type=module <<'JS'
import {recoveryGeometry} from './extension/recoveryGeometry.js';
const area = {x:1920, y:312, width:1366, height:768};
const monitors = [{...area, area, index:1, virtual:true}];
for (const y of [301,312,400])
    console.log(y, recoveryGeometry({x:1950,y,width:1200,height:900}, monitors));
JS
```

Les trois résultats sont null. À y = 400, 220 pixels dépassent en bas, même avec la zone utile maximale. À y = 301, les 11 premiers pixels sont hors écran. Dans recoveryGeometry.js, les deux rectangles de contrôle de 36 × 32 restent visibles au moins à moitié. La fonction sort avant d’examiner la zone utile. C’est conforme à son objectif de récupération des titres, insuffisant pour ajuster une fenêtre au dépôt. Le délai unique de 420 ms et les exclusions de windowRecovery.js limitent aussi la prise en charge. Aucun conflit actif avec O-Tiling démontré.

Correction à tester dans windowRecovery.js et recoveryGeometry.js. Distinguer un changement de moniteur par déplacement d’un redimensionnement manuel. Pour une fenêtre flottante déposée sur le virtuel, contrôler les quatre bords dans get_work_area_for_monitor, réduire seulement les dimensions excessives puis recadrer. Préserver les chevauchements volontaires, les fenêtres gérées en mosaïque et le plein écran. Tester les deux sens, la taille minimale du client, le panneau supérieur et l’absence de second déplacement. Comparer avec « Centrer à 80 % » en mode flottant.

### P1 · Steam apparaît seul

À 01 h 32 CET, catalogue Acer et raccourci reconnus, Steam arrêté, contrôle et session interactive disponibles. Essai unique via `distributed-desktops launch acer 'Borderlands 2.desktop' --profile auto --target current`. Le compagnon rapporte DONE / START_REQUESTED. Steam passe à actif, seul visible selon l’utilisateur. Jusqu’à environ 50 secondes après la demande, ni le lanceur ni le jeu ne sont détectés aux relevés. Une exécution brève entre deux relevés reste possible. Le refus APP_ALREADY_RUNNING de dd/steam_launch.py explique un nouvel essai ordinaire avec Steam ouvert, pas cet essai à froid.

À 01 h 33 min 47 s, game_session et game_recent_add passent à true dans les relevés. Une session 49520 existe sur l’Acer et Steam a ajouté au moins un processus au cours des cinq dernières minutes. Ni game_launcher ni borderlands_running ne sont positifs à ce stade. Même état à 01 h 34 min 16 s, Steam indique déjà lancé selon l’utilisateur. Un auxiliaire ou un nom non reconnu suffit à expliquer cet écart. Le diagnostic doit distinguer les étapes de préparation, de lancement et d’affichage.

- dd/backend.py, lignes 368–382 et 477–478, arrête la collecte des erreurs après 3 s en lancement normal ou 22 s en relance. Distinguer la transmission, l’apparition du processus, sa sortie et la fenêtre observée. Tester un échec à 5 s et un démarrage lent. Ne conserver que des codes d’erreur filtrés.
- dd/steam_events.py renvoie les mêmes clés absentes pour un journal illisible et un journal valide sans événement récent. dd/steam_probe.py peut omettre game-session si un environnement est illisible. Les trois valeurs null observées ne permettent donc pas d’attribuer la panne à Proton, MangoHud ou Waypipe. Renvoyer false en absence vérifiée et réserver null aux cas indéterminés. Tester aussi les événements antérieurs à la demande.
- extension/extension.js, lignes 804–806, affiche « Démarrage demandé » avant le clic. Afficher les paramètres prévus, puis l’état réel après le clic. Présenter aussi game_recent_add dans extension/machines.js.

Pour trancher, corréler sur l’Acer les événements 49520 de gameprocess_log.txt avec l’heure du lancement et le résultat d’un démarrage depuis la bibliothèque Steam locale. Si le lancement local réussit, comparer à profil identique avec puis sans MangoHud via Waypipe. Ne pas fermer une session de jeu pour ce contrôle. Le journal Steam du Dell ne documente pas le processus de l’Acer.

## Contrôle avant diffusion

| Parcours | Changement | À vérifier en session GNOME 51 |
|---|---|---|
| Coin actif | Survol sans barrière entre écrans | Tester le moniteur externe et la traversée vers le Dell. Vérifier l’absence de double bascule et le plein écran. |
| Version active | Comparaison du compagnon et du code chargé | Vérifier Mon identité, puis doctor --bridge après reconnexion. |
| Borderlands 2 | Reconnaissance du raccourci par la commande locale | Vérifier la détection sur Acer, le refus sans confirmation, la relance confirmée et le lancement fenêtré, la détection du processus et la restauration sans deuxième lancement. |
| Écran virtuel décalé | Rendre les coins de la barre de titre accessibles | Rejouer le déplacement haut puis bas de la recette du bureau étendu. Contrôler la stabilité après reconnexion et la désactivation dans Écrans. |
| O-Tiling | Priorité dès l’activation et jusqu’à la fin de la désactivation | Avec une fenêtre de test, vérifier la mention dans Fenêtres Waypipe avant et après bascule. Contrôler le placement sans lancer de jeu ni modifier la topologie. Interrompre l’essai en cas de clignotement. |
| Fenêtres Waypipe sans O-Tiling | Ajustement à la zone utile sans intervention pendant le glissement | Ouvrir Steam en mode fenêtré. Le déplacer par la souris puis au clavier entre deux écrans de tailles et échelles différentes. Vérifier les quatre bords, le retour à la taille précédente, le redimensionnement manuel et le plein écran. Garder une fenêtre locale comme témoin. |
| Installation seule | Détection du compagnon absent dans les préférences et accès à l’ajout depuis le menu vide | Profil vierge, libellés français et anglais |
| Reconnexion | Accord par poste, profil unique et trousseau, refus expliqué | Redémarrer, renouveler le mot de passe du partage, connecter, révoquer, vérifier le refus |
| Placement | Apprentissage après stabilisation et restauration unique | Écran à gauche, échelles différentes, déconnexion et nouveau numéro Meta |
| Activités sur le poste écran | Activation de la connexion après stabilisation de la fenêtre | Démarrer avec Activités visible sur le poste écran, tester avec Remmina fermé puis déjà lancé. Quitter le plein écran et vérifier que le choix est conservé. |
| Survol | Le focus du pointeur ne recadre plus la liste | Laisser les lignes du haut et du bas partiellement visibles et déplacer la souris de l’une à l’autre sans actionner la molette |
| Catalogue long | Molette et pavé tactile, maintien du focus visible, navigation par page | À 100 et 150 %, défiler puis cliquer au milieu et en fin de liste. Vérifier les flèches, Début, Fin, Page suiv., Page préc. et la sortie vers le menu parent |

La revue est statique et automatisée. Aucun essai graphique réel dans le bac à sable. Les erreurs NLA du Dell ne suffisent pas à identifier la cause d’un changement de mot de passe.

Avant publication, choisir une licence compatible et une identité de publication à la place de la licence privée et de l’UUID d’exemple. Prévoir la distribution du compagnon hors ZIP, vérifier les appels externes, les consentements, le presse-papiers et le nettoyage à la désactivation selon les [règles de revue GNOME](https://gjs.guide/extensions/review-guidelines/review-guidelines.html). Le ZIP Shell 51 reste expérimental.

## Contrôles de base



| Situation | Friction constatée | Décision et contrôle |
|---|---|---|
| Retrouver un ordinateur connu | Les interfaces et empreintes repoussaient les profils sous la ligne de flottaison | Accueil sur les profils. Identité, version et boutons de copie dans un onglet dédié. |
| Ajouter un poste sur câble | Confusion entre interface du pair et interface locale | Nom facultatif. Interface proposée à l’enregistrement pour une route privée directe unique. Un champ explicite reste prioritaire. Tests de refus avec passerelle, boucle locale, entrée invalide et routes ambiguës. |
| Choisir les clés | Obligation de vider le chemin avant de sélectionner un autre fichier | Le sélecteur remplace la valeur après choix. Une annulation conserve le chemin. La clé Waypipe reste facultative pour les bureaux. |
| Accorder des droits | Alias commençant par un tiret rejeté tardivement. Activation proposée sans lecture. | Validation avant inspection ou sauvegarde. Aucun droit ajouté implicitement. |
| Reprendre après veille | La disparition d’un poste pouvait faire croire à la perte du profil | Dans Activités, les cartes laissent place au nom et à l’état de connexion. À la reprise, relecture avant confirmation. |
| Parcourir un grand catalogue | Shell décide du défilement à l’ouverture, avant la réponse distante | Zone défilante verticale indépendante. Hauteur maximale de 46 % de l’écran ou 30 % en hybride. Test de 100 lignes, focus clavier, page suivante et retour. |
| Comprendre un refus | Des titres sans action semblaient lançables. Les diagnostics mélangeaient droits, clés et transport. | Mention Catalogue uniquement, accès aux préférences, test Waypipe distinct, codes techniques repliés et échecs de recherche signalés. |
| Utiliser la dalle de l’Acer | Confusion entre bascule de session et extension physique | Aperçu local distinct des cartes. GNOME gère le placement et sa confirmation. Un moniteur virtuel seul ne permet pas d’identifier le client. |

## Recette sur matériel

1. Avec les profils existants, ouvrir le menu puis Activités avec Super. Vérifier le focus et la lisibilité à deux facteurs de zoom. Contrôler le chevauchement avec les fenêtres et le champ de recherche. Annuler une bascule et vérifier que Remmina reste visible.
2. Ouvrir un catalogue de plus de 100 éléments. Atteindre les deux extrémités à la molette, au pavé tactile et au clavier. Passer à la page suivante puis revenir. Ouvrir la confirmation et l’annuler. Le contrôle actif doit rester visible.
3. Déconnecter puis rétablir la liaison hors de tout travail distant. Le profil doit rester visible et les cartes revenir sans rejouer de lancement. Refaire le test après veille et verrouillage.
4. Dans les préférences, tester le contrôle puis Waypipe. Un refus doit expliquer la prochaine action. Vérifier ensuite visuellement une fenêtre de Calculatrice. Ne renouveler une invitation que si le diagnostic le justifie.
5. Connecter Remmina depuis l’Acer au Dell. Vérifier le nouvel écran dans le schéma, le positionner dans GNOME et déplacer une fenêtre vide. Vérifier que les écrans existants gardent leur ordre après reconnexion.

## À mesurer ensuite

Priorité aux obstacles observés sur matériel. Relever l’étape où l’utilisateur hésite, les libellés qu’il comprend, le premier échec et sa capacité à le corriger sans terminal. Contrôler avec Orca l’annonce du nom, du bureau actif et des erreurs. Les cartes restent une surcouche et peuvent recouvrir des vignettes sur un petit écran. Le test Waypipe vérifie des prérequis, seul l’affichage réel valide le lancement.
