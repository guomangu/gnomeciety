# Audit des parcours GNOME · 0.7.1

Revue du Shell 51.2 installé, des formulaires, de la configuration locale et des journaux du Dell le 28 décembre 2026. Le QA et les quatre spécialités ont relu les parcours. Les scénarios GJS utilisent des doubles d’acteurs et des données synthétiques. Aucune observation directe d’un utilisateur, mesure de temps ou validation visuelle en session réelle.

## Parcours corrigés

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
