# dd-preflight

`input.session` est une opération LAN réservée au mode contrôle avec profil existant et droits non vides. Le compagnon vérifie le profil de réception en attente ou exige un appairage complet pour demander la réception. Le planificateur rejette ce nom comme droit permanent.

Depuis la racine, `cargo run --locked --offline --quiet --bin dd-preflight` imprime un objet JSON de schéma 1. Chaque état vaut `available`, `blocked`, `absent` ou `unknown`.

- `main.rs` vérifie la présence des exécutables dans les répertoires absolus du PATH. La sonde réseau exécute uniquement `/usr/bin/ip -j -4 addr show`, ignore ses deux sorties et borne son attente à deux secondes. Un échec avec code retour est classé bloqué sans diagnostic plus précis.
- `render` signifie qu’un périphérique de rendu DRM est lisible, sans préjuger de son accélération.
- `session.rs` sonde les sockets locaux du bus et de Wayland. Aucun poste distant n’est contacté.

Valider les cas d’erreur avec `cargo test --offline --locked`, puis confronter les états à la session réelle.

## Contrat local de transport

`dd-preflight ssh-plan` ne lance aucune commande. Il reçoit sur son entrée
standard neuf champs UTF-8 terminés chacun par NUL (16 Kio au total) dans
cet ordre : mode (`control` ou `waypipe`), IPv4, interface, utilisateur,
réseau (`lan` ou `wan`), chemin de clé de contrôle, chemin de clé Waypipe
ou chaîne vide, opération et permissions séparées par des virgules.
En succès, chaque argument OpenSSH se termine par NUL, destination comprise.
La commande distante fixe relève du backend. Ne pas journaliser ce flux
local, qui contient le compte, l’adresse et le chemin de l’identité.
Sur refus, aucun argument et un code court sur stderr. Vérifier avec
`cargo test --frozen`, `cargo fmt --check` et
`cargo clippy --all-targets --frozen -- -D warnings`.

Le transport de `pair.request` exige le mode de contrôle, un LAN et une
permission existante de lecture des bureaux ou du catalogue. Cette opération
ne peut pas être ajoutée à la liste des droits du profil.

Le plan SSH de display.connect exige le canal de contrôle LAN et la lecture des bureaux. Vérifier les refus dans tests/test_plan.py après make native.
