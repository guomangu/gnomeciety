# Audit des parcours GNOME · 0.12.6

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
