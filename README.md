# Ordinateurs pour GNOME 51 · 0.8.0 expérimentale
[Assistant GNOME, mise à jour et premier lancement Waypipe](docs/ASSISTANT.md)

[Essai guidé Dell vers Acer](recette/README.md) ·
[Aperçu, changement de bureau et retour](docs/BASCULE.md) ·
[Configurer les deux compagnons et tester le câble](docs/CONNEXION.md) · [Installer la version 0.8.0](README.fr.md)

[Audit des parcours et recette visuelle](docs/AUDIT_UX.md)

**Accès rapide** — Activer **Ordinateurs → Mode bureau hybride** sur le Dell.
Les cartes des bureaux LAN autorisés sont importées automatiquement, y compris
après reconnexion. Appuyer sur **Super** pour les consulter. Dans le menu en haut à droite, **Écrans** affiche la disposition, guide le partage RDP et permet de placer l’écran virtuel ou de déplacer la fenêtre active. Voir [le dépannage après redémarrage](docs/ASSISTANT.md).

Ouvrir une application sur un autre poste personnel et piloter ses bureaux depuis le menu GNOME. **SSH, catalogue, lecture et aller-retour entre bureaux validés sur le LAN Dell–Acer depuis le terminal.** Le compagnon utilise Python et Gio avec une sonde et une politique de transport SSH en Rust. Les deux seuls adaptateurs de lancement sont Calculatrice GNOME et Steam natif. La connexion et la fermeture de Remmina ou Moonlight restent manuelles. Aucune garantie de capture isolée, de son ou de performances. Garder la capture désactivée tant que la source reste incertaine.

Dans les préférences de l’extension, ouvrir l’onglet **Mon identité**
pour copier les informations locales vers le formulaire de l’autre poste.
La commande `distributed-desktops identity` affiche les mêmes données personnelles.
Éviter de joindre cette sortie à un rapport public.

Pour comparer le RPM installé et la commande système à ce dépôt, lancer `make check-rpm`. Une compilation ne remplace pas le paquet installé.

Depuis la racine, compiler la sonde puis lancer le diagnostic sans installation ni machine distante

```sh
make native
./distributed-desktops doctor --json
./distributed-desktops demo
DD_SIMULATE=1 ./distributed-desktops check-host acer --connect
make check
make package
```

- [Installation et dépendances](README.fr.md) · [Guide des postes et dépannage](docs/README.md) · [Précautions](SECURITY.md)
- [Validation et limites](STATUS.md) · [Objectifs ouverts](ROADMAP.md) · [Cahier des charges](CAHIER_DES_CHARGES.md)
- [Architecture](ARCHITECTURE.md) · [Compagnon](dd/README.md) · [Sonde Rust](crates/README.md) · [Extension](extension/README.md) · [Activation](data/README.md) · [Distribution](packaging/README.md) · [Tests](tests/README.md)

Usage privé. Les noms de bus et l’UUID sont provisoires. Aucun client tiers inclus.
