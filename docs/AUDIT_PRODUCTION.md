# Ordinateurs 0.12.21 · audit du 30 décembre 2026

Cet audit décrit la 0.12.21. Depuis la 0.12.24, la distribution DNF passe par [un seul RPM](../README.fr.md#installation-avec-dnf).

**Décision proposée — recette privée uniquement.** L’extension cible GNOME 51. Le compagnon local et celui de la machine de jeu interviennent à des endroits différents. Le ZIP seul ne suffit pas pour reproduire l’ensemble des corrections.

## Ce qui a été observé

| Priorité | Défaut ou risque | Correction et limite |
|---|---|---|
| Haute | Clics reçus, rotation interrompue | Dans le banc GNOME 51.2, KWin verrouillait la surface parente. Après un mouvement, une sous-surface redevenait interactive et le verrou sautait. Le contrôleur suit désormais la réactivité et les dimensions des couches superposées. Essai positif avec un client SDL. |
| Haute | La demande de contrôle des raccourcis GNOME peut interrompre la première capture | Aucun clic en attente ne doit être rejoué après un dialogue. Répondre au dialogue selon son choix puis cliquer à nouveau. Le banc utilise Échap. La capture reste facultative, limitée au plein écran identifié et au libellé de capture du pointeur. |
| Haute | La fenêtre peut changer de moniteur pendant la sortie temporaire du plein écran | Le gestionnaire générique exclut le compositeur imbriqué. Si la taille, la position du cadre et du tampon et l’échelle concordent, aucun cycle supplémentaire. Sinon la destination est retenue même après reconstruction des objets moniteurs de GNOME. Le retrait physique à chaud reste à tester. |
| Haute | Démarrage forcé en 1080p et adaptation incomplète des formats | KWin négocie ses dimensions. Le lanceur isolé reprend la sortie après deux observations concordantes avec la racine X11, dans un délai maximal d’une seconde. À défaut, il conserve la demande 1080p. Le contrôleur accepte aussi une rotation ou la croissance d’un seul axe pour un enfant de rendu précédemment identifié. |
| Haute | Le contrôleur acceptait seulement les noms de socket commençant par wayland- | Il reconnaît aussi waypipe- sous les mêmes contraintes de nom local. La session privée et les identités restent contrôlées. Le banc a vérifié cette branche. |
| Moyenne | Double copie de l’extension avec le RPM et le store | Un second RPM contient le compagnon et son schéma privé. Les deux RPM sont mutuellement exclusifs. Ne pas installer le ZIP par-dessus le RPM complet. |
| Moyenne | Validation du ZIP trop tardive | La construction contrôle aussi les métadonnées, le schéma déclaré, les imports locaux simples et les entrées vides. Les contrôles ne prouvent ni les droits de distribution ni l’absence de données sensibles. |

## Preuves et portée

- `make package check-session` a validé 414 tests Python, 9 Rust et 8 contrôles de distribution, les schémas GSettings, les traductions, les préférences, les deux archives RPM extraites et la CLI sur un bus privé simulé. Les deux RPM sont privés et non signés. Les empreintes SHA-256 ont été contrôlées.
- Le ZIP a effectué cinq cycles ACTIVE puis INACTIVE sous GNOME 51.2 dans un profil temporaire. Les services de bureau absents du banc ont émis des avertissements. Aucun échec JavaScript de l’extension observé pendant ces cycles.
- `bash tests/isolated-lab.sh` a obtenu **1280 × 720 → 768 × 1024 → 1280 × 720**, deux clics et sept déplacements relatifs de (50, 30) dans SDL2. Une répétition initiale a perdu un clic pendant le démarrage. Après synchronisation sur la disponibilité du client SDL, deux exécutions consécutives ont reproduit les deux clics, les sept mouvements et les trois tailles attendues. Le banc traverse GNOME, KWin, Waypipe local et Xwayland-Satellite. La souris est virtuelle, les réglages et l’attestation du jeu sont simulés. Le contrôle du processus parent Waypipe et la mesure initiale sont réels. Pas de réseau, de H.264 matériel ni de Proton dans ce test.
- Le test de sortie à échelle fractionnaire utilise des objets GNOME simulés. Les essais X11 d’agrandissement contrôlé utilisent des fenêtres simulées. Un moteur qui dessine à une résolution fixe dans un tampon de taille correcte peut conserver des bandes ou un zoom.

## Avant soumission au store

1. **Droits et provenance.** Le RPM indique LicenseRef-Private et le ZIP ne contient aucune licence. Obtenir l’autorisation de diffusion, inventorier les emprunts et choisir une licence compatible avec GNOME Shell. Le mainteneur doit comprendre et justifier les modifications assistées. Le guide GNOME exclut les extensions générées par IA et distingue l’assistance au développement. Une réussite aux tests ne vaut pas acceptation.
2. **Identité.** Remplacer l’UUID provisoire par un espace de noms maîtrisé et indiquer le dépôt de support. Le nom D-Bus d’exemple figure dans deux modules du ZIP et plusieurs composants du compagnon. Préparer une migration coordonnée des services, préférences et anciennes installations. L’exigence HTTPS et le refus de l’identité D-Bus provisoire relèvent du contrôle interne.
3. **Vie privée et entrées.** Vérifier le consentement au presse-papiers, la transmission du mot de passe de partage et les refus d’appairage. La description déclare la capture. Expliquer au réviseur le sondage du clic gauche et de Super toutes les 16 ms, la touche virtuelle Ctrl droit et les dépendances aux acteurs internes de Mutter. Un clic très bref peut échapper au sondage. Ne pas étendre l’autorisation à toutes les fenêtres KWin. Les applications ordinaires restent exclues et le profil spécialisé actuel cible le raccourci Steam 49520.
4. **Maintenance.** Revoir les appels aux programmes externes de displayLink.js, performance.js, screens.js et des préférences, avec arrêt du compagnon en cours de requête. Vérifier la fin des processus après annulation. Surveiller les avertissements asyncio de PyGObject avant Python 3.16. Le débit vidéo demandé, les profils de jeu et certains identifiants demeurent spécialisés. Vérifier aussi l’installation sur une machine propre sans les dépendances de développement.
5. **Décision.** Relancer `python3 packaging/publication.py --public build/*.shell-extension.zip` sur le seul ZIP candidat. La version actuelle échoue sur l’UUID, l’adresse de support, la licence et les deux occurrences D-Bus. Ne pas publier en l’état.

Références consultées le 30 décembre 2026 — [règles de revue GNOME](https://gjs.guide/extensions/review-guidelines/review-guidelines.html) et [métadonnées de l’extension](https://gjs.guide/extensions/overview/anatomy.html).

## Recette physique à mener avant diffusion

Utiliser deux postes de test autorisés avec les mêmes versions. Sur le poste d’affichage, activer **Options → Jeux · retenir la souris** et choisir le raccourci de jeu reconnu en compatibilité accrue. En partie, vérifier la rotation continue dans les deux axes, la sensibilité, les clics, Super, Alt + Tab, puis le retour au jeu. Refaire un clic après transfert si la capture est libérée. Vérifier la sortie avec Ctrl droit directement dans KWin si Super ne suffit pas.

Déplacer la fenêtre dans les deux sens entre deux écrans de même échelle mais de formats différents puis un écran à 250 %. Inclure un aller-retour rapide, une rotation, une déconnexion et une désactivation de l’extension. Vérifier les quatre coins, la position du clic, le retour du curseur et l’absence de boucle ou de fenêtre bloquée. Distinguer les dimensions logiques GNOME, la sortie physique Wayland, la racine X11 et le rendu du jeu. Si la racine et la sortie divergent, la correction X11 est suspendue par conception. Ne pas forcer un redimensionnement global du bureau.
