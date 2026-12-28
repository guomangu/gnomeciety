# Architecture et contrats

Le Shell GJS utilise Gio asynchrone. Le panneau et le pont Meta vivent dans la session déverrouillée. Les préférences GTK restent dans un processus séparé. Le compagnon traite Manager1 et SearchProvider2 via la boucle GLib et exécute le transport dans un pool borné. SQLite local sérialise les réservations et les tickets. Aucun serveur réseau supplémentaire.

Le diagnostic natif dd-preflight est compilé avec Rust et Cargo 1.100.1, sans téléchargement. Le service et ses transports restent en Python ≥ 3.11 et PyGObject. Le portage complet nécessite encore les bibliothèques Rust du service. Le verrou Cargo.lock est versionné et la construction utilise [Cargo en mode frozen](https://doc.rust-lang.org/cargo/commands/cargo-build.html). Le test de session exécute un [courtier D-Bus privé](https://dbus.freedesktop.org/doc/dbus-run-session.1.html). Références consultées le 28 décembre 2026.

Le contrat [XML](docs/bus.xml) provient de dd.service.XML. Sur SSH, envoyer un objet UTF-8 par ligne, LF inclus dans la limite de 1 Mio. Commencer par {"v":1,"id":"r1","op":"hello"}. La réponse porte v, id, ok et capabilities ou error. Les demandes suivantes ciblent catalog.list, workspaces.list, workspace.activate (session, workspace, revision), app.prepare (app, profile), display.connect (sans cible fournie) ou status (capacités). Le compagnon pagine le catalogue par 100. Les statuts d’opérations sont locaux. La souscription distante reste à développer.

Les opérations réutilisent un identifiant pendant dix minutes. Un résultat UNKNOWN_OUTCOME exige une vérification avant nouvelle action. START_REQUESTED signifie uniquement que le transport a démarré. Les essais automatisés ne certifient aucun affichage physique.

En 0.3.0, la sonde native construit aussi les arguments OpenSSH avec ssh-plan. Les appels passent par des champs séparés par NUL, sans interpréteur de commandes. Le compagnon Python contrôle la route puis assure les échanges asynchrones. check-host évalue la préparation locale et, uniquement sur demande, compare les capacités du pair. Le protocole utilise les opérations hello et status existantes.

En 0.4.0 le processus de préférences GTK4/libadwaita lit et modifie les profils via la CLI asynchrone. Le Shell conserve uniquement le menu, le pont et les appels Gio. Les modifications ciblées sont sérialisées sous verrou et le service invalide le cache des hôtes modifiés. L’appairage SSH reste une opération explicite locale sur chaque poste, séparée de l’éditeur. Référence [préférences GNOME](https://gjs.guide/extensions/development/preferences.html), consultée le 28 décembre 2026 pour GNOME 51.

La demande publique `pair.request` passe uniquement sur un canal de contrôle
LAN déjà autorisé en lecture. Une demande en attente par pair expire après
600 secondes dans la base SQLite de session. Sa réception ne modifie pas les
clés SSH. La décision est locale et séparée du transport. Le signal de
session `RevealWorkspace` transporte hôte, session et bureau pour ouvrir
le menu GNOME. Les deux dernières valeurs vides demandent la liste.
Aucun résultat de bureau ne déclenche directement une activation.

Les associations hybrides gardent les références Mutter dans le Shell
local uniquement. Les titres et PID ne sont ni enregistrés ni utilisés pour
déduire l’identité d’une application.
