# Compagnon natif

[preflight](preflight/README.md) contient la sonde autonome et la préparation des arguments OpenSSH. Le manifeste et le verrou Cargo à la racine ne référencent aucune bibliothèque externe. Depuis la racine, lancer `cargo test --locked --offline`. Cargo génère `target/`, exclu de Git.
