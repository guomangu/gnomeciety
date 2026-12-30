# Préparer le ZIP pour GNOME Extensions

Voir aussi [l’audit de la version 0.12.21](AUDIT_PRODUCTION.md).

Cible vérifiée le 29 décembre 2026 pour GNOME Shell 51. Le ZIP contient le code GJS, les métadonnées, le style, les traductions et le schéma XML. Le compagnon, ses dépendances et les profils restent séparés. Le [RPM unique](../README.fr.md#installation-avec-dnf) fournit les deux composants. Le ZIP sert uniquement à préparer le store. Utiliser une session de test dédiée pour éviter de masquer l’extension système. Revoir la fourniture du compagnon aux utilisateurs du store avant toute publication.

Depuis la racine du projet, après `make package`, contrôler le fichier exact qui vient d’être construit.

```sh
archive="build/$(python3 -c 'import json; print(json.load(open("extension/metadata.json"))["uuid"])').shell-extension.zip"
python3 packaging/publication.py "$archive"
python3 packaging/publication.py --public "$archive"
```

Le premier contrôle cherche les marqueurs connus de la recette, y compris dans les traductions compilées, les chemins personnels courants et les entrées ZIP inattendues. Le second applique aussi les critères internes de diffusion. Ces contrôles ciblés ne prouvent ni l’absence de données privées ni la compatibilité d’une licence. Examiner le diff, les chaînes et la liste des fichiers avant toute soumission.

## Décisions avant diffusion

- Choisir une identité contrôlée par le mainteneur, migrer l’UUID et les noms D-Bus d’exemple en coordonnant le compagnon, les scripts et les profils déjà installés. Indiquer le dépôt public de support dans les métadonnées.
- Valider les droits sur le code et les dépendances et joindre une licence compatible avec la GPL de GNOME Shell. Le statut privé actuel du RPM ne règle pas la licence du ZIP.
- Relire et pouvoir expliquer tout le code, y compris les contributions assistées. Vérifier le nettoyage à la désactivation, les sous-processus, le consentement au partage, la déclaration d’accès au presse-papiers, la capture du pointeur et la libération des raccourcis.
- Tester sans profil, sans compagnon, puis avec un hôte autorisé différent des machines de recette. Essayer une application Wayland et une X11, le refus d’autorisation, l’arrêt du compositeur et le retour au mode direct. Vérifier que désactiver l’extension ne ferme aucune application.
- Refaire séparément la revue du paquet source Fedora et de ses dépendances en environnement propre. L’accès au guide Fedora a été refusé lors de cette vérification. Ne pas annoncer de validation Fedora.

Consulter les [règles de revue GNOME](https://gjs.guide/extensions/review-guidelines/review-guidelines.html) et la [structure des métadonnées](https://gjs.guide/extensions/overview/anatomy.html). Aucun des contrôles locaux ne soumet de fichier.
