# dd-preflight

Depuis la racine, `cargo run --locked --offline --quiet --bin dd-preflight` imprime un objet JSON de schéma 1. Chaque état vaut `available`, `blocked`, `absent` ou `unknown`.

- `main.rs` vérifie la présence des exécutables dans les répertoires absolus du PATH. La sonde réseau exécute uniquement `/usr/bin/ip -j -4 addr show`, ignore ses deux sorties et borne son attente à deux secondes. Un échec avec code retour est classé bloqué sans diagnostic plus précis.
- `render` signifie qu’un périphérique de rendu DRM est lisible, sans préjuger de son accélération.
- `session.rs` sonde les sockets locaux du bus et de Wayland. Aucun poste distant n’est contacté.

Valider les cas d’erreur avec `cargo test --offline --locked`, puis confronter les états à la session réelle.
