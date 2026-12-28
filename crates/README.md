# Compagnon natif

[preflight](preflight/README.md) contient la première sonde autonome. Le manifeste et le verrou Cargo à la racine ne référencent aucune bibliothèque externe. Depuis la racine, lancer `cargo test --locked --offline`. Cargo génère `target/`, exclu de Git.
