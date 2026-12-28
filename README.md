# Ordinateurs pour GNOME 51 · 0.1.0 expérimentale

Ouvrir une application sur un autre poste personnel et piloter ses bureaux depuis le menu GNOME. **Tests hors ligne uniquement.** Le compagnon de cette version utilise Python et Gio. Les deux seuls adaptateurs de lancement sont Calculatrice GNOME et Steam natif. La connexion et la fermeture de Remmina ou Moonlight restent manuelles. Aucune garantie de capture isolée, de son ou de performances. Garder la capture désactivée tant que la source reste incertaine.

Depuis la racine de ce dépôt, sans installation ni machine distante, essayer

```sh
./distributed-desktops doctor --json
./distributed-desktops demo
make check
make package
```

- [Installation et dépendances](README.fr.md) · [Guide des postes et dépannage](docs/README.md) · [Précautions](SECURITY.md)
- [Validation et limites](STATUS.md) · [Objectifs ouverts](ROADMAP.md) · [Cahier des charges](CAHIER_DES_CHARGES.md)
- [Architecture](ARCHITECTURE.md) · [Compagnon](dd/README.md) · [Extension](extension/README.md) · [Activation](data/README.md) · [Distribution](packaging/README.md) · [Tests](tests/README.md)

Usage privé. Les noms de bus et l’UUID sont provisoires. Aucun client tiers inclus.
