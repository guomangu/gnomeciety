# Architecture et contrats

Le Shell GJS utilise Gio asynchrone. Le panneau et le pont Meta vivent dans la session déverrouillée. Les préférences GTK restent dans un processus séparé. Le compagnon traite Manager1 et SearchProvider2 via la boucle GLib et exécute le transport dans un pool borné. SQLite local sérialise les réservations et les tickets. Aucun serveur réseau supplémentaire.

Décision de prototype du 28 décembre 2026. Rust et Cargo absents, téléchargement impossible dans la session. Le repli Python ≥ 3.11 utilise la bibliothèque standard et PyGObject déjà fournis par la plateforme. Aucun environnement Python tiers à distribuer. Le portage Rust avec verrou Cargo reste ouvert.

Le contrat [XML](docs/bus.xml) provient de dd.service.XML. Sur SSH, envoyer un objet UTF-8 par ligne, LF inclus dans la limite de 1 Mio. Commencer par {"v":1,"id":"r1","op":"hello"}. La réponse porte v, id, ok et capabilities ou error. Les demandes suivantes ciblent catalog.list, workspaces.list, workspace.activate (session, workspace, revision), app.prepare (app, profile) ou status (capacités). Le compagnon pagine le catalogue par 100. Les statuts d’opérations sont locaux. La souscription distante reste à développer.

Les opérations réutilisent un identifiant pendant dix minutes. Un résultat UNKNOWN_OUTCOME exige une vérification avant nouvelle action. START_REQUESTED signifie uniquement que le transport a démarré. Les essais automatisés ne certifient aucun affichage physique.
