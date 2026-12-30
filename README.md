# Ordinateurs pour GNOME 51 · 0.12.39 expérimentale

[Diagnostic de charge et essais multiécrans](STATUS.md) · [Tester le passage du pointeur](docs/PARTAGE_ENTREES.md) · [Codex sur le Dell](docs/ASSISTANT.md#codex-sur-un-bureau-à-échelles-différentes)

[Retrait d’un écran virtuel](docs/ASSISTANT.md#fermer-un-écran-virtuel) · Ses fenêtres rejoignent un bureau dédié. Un écran vide ne crée aucun bureau. Voir [le diagnostic O-Tiling et Mutter](STATUS.md#fermeture-du-moniteur-virtuel--30-décembre-2026) et [le correctif natif séparé](packaging/README.md#mutter-512-sur-fedora-45).

[Retour du poste distant après redémarrage](docs/ASSISTANT.md#redémarrage-du-seul-poste-distant) · Contrôler séparément le bureau étendu et le passage des entrées.

[Reprise multi-postes](docs/ASSISTANT.md#reprise-multi-postes) · Les applications Waypipe, les bureaux isolés et les écrans autorisés reprennent à l’ouverture de GNOME. Un poste absent peut rejoindre la session plus tard. Le choix du profil clavier et souris reste distinct.

[Capture native KWin](native/README.md) · [Caméra et diagnostic](docs/ASSISTANT.md#caméra-en-plein-écran-isolé) · [Validation et incident RDP](STATUS.md)

**Ordinateurs → ordinateur distant → Partager clavier et souris** ouvre un [plan de placement](docs/PARTAGE_ENTREES.md#démarrer). Le RPM privé contient le moteur de partage. La grille des applications conserve la liaison. Les accords que GNOME permet de mémoriser sont réutilisés pour le même profil. Cochez **Lancer aussi ce partage à l’ouverture de session** dans la fenêtre de placement ou activez une direction connue dans **Options → Clavier et souris au démarrage**. Si le poste distant démarre plus tard, le profil automatique attend le réseau, GNOME puis le déverrouillage sans relance manuelle. [Configurer le démarrage automatique](docs/PARTAGE_ENTREES.md#enregistrer-et-démarrer-automatiquement).

[Enregistrer et relancer un partage à l’ouverture de session](docs/PARTAGE_ENTREES.md#enregistrer-et-démarrer-automatiquement) depuis Options. Le démarrage automatique du clavier et de la souris demande un profil choisi. Pendant un partage actif avec un profil vérifié, le Dell tente automatiquement de se reconnecter après une veille ou un redémarrage de l’Acer.

[Installer avec DNF](README.fr.md#installation-avec-dnf) · Le même paquet `distributed-desktops` réunit l’extension, le compagnon et les outils sur les deux ordinateurs.

Chaque ordinateur a un seul menu. Le mode hybride est actif dès l’ouverture de session pour les bureaux LAN autorisés. Utilisez **Ordinateurs → Acer → Bureaux** pour les consulter.

[Partager le clavier et la souris sans retour vidéo](docs/PARTAGE_ENTREES.md) · Lan Mouse isolé, réception à la demande sur le poste associé avec accès complet et choix du bord sur le poste de contrôle.

[Afficher une fenêtre déjà ouverte et utiliser Voir · Remmina](docs/ASSISTANT.md#fenêtre-déjà-ouverte-sur-le-poste-distant). Le partage est en lecture seule et nécessite une sélection sur le poste distant.
[Préparation de la publication GNOME Extensions](docs/PUBLICATION.md)

Un nouveau jeu isolé reconnu rejoint l’écran principal de GNOME. Après un déplacement, GNOME conserve le plein écran déjà adapté et relance la négociation si le cadre, le tampon ou l’échelle le nécessitent. Le jeu peut conserver sa propre définition. [Choisir entre Normal · Waypipe et Compatibilité accrue · plein écran isolé sans MangoHud](docs/ASSISTANT.md#bureau-isolé-par-application)

Pour la [correction des débordements X11 du jeu isolé](docs/ASSISTANT.md#débordement-du-jeu-dans-le-bureau-isolé), installer la version 0.12.39 sur les deux postes.

Les deux modes demandent H.264 pour les tampons compatibles. [Mesurer le débit réel](docs/ASSISTANT.md#jouer-sur-le-câble-ethernet).

[Caméra et capture de la souris en plein écran isolé](docs/ASSISTANT.md#caméra-en-plein-écran-isolé)

[Assistant GNOME, mise à jour et premier lancement Waypipe](docs/ASSISTANT.md)
[Bureau étendu et fenêtres hors écran](docs/ASSISTANT.md#bureau-étendu-et-fenêtres-hors-écran)

[Essai guidé Dell vers Acer](recette/README.md) ·
[Aperçu, changement de bureau et retour](docs/BASCULE.md) ·
[Configurer les deux compagnons et tester le câble](docs/CONNEXION.md) · [Installer la version 0.12.39](README.fr.md)

[Version active, coin supérieur gauche et lancement de Borderlands 2](docs/ASSISTANT.md#vérifier-le-shell-et-lancer-borderlands-2)

[Fenêtres Waypipe sur plusieurs écrans et priorité à O-Tiling](docs/ASSISTANT.md#fenêtres-waypipe-sur-plusieurs-écrans) · [Audit des parcours et recette visuelle](docs/AUDIT_UX.md)

**Accès rapide** — Installer le compagnon sur les deux ordinateurs et ouvrir le menu **Ordinateurs → nom du poste → Étendre l’écran**. Sur le poste écran, accepter le premier accès. Le menu **Écrans** permet de [synchroniser le mot de passe du partage](docs/ASSISTANT.md#reconnexion-automatique), de retenir la disposition et de révoquer l’accès.

Depuis la 0.12.34, étendre le bureau met temporairement en pause le partage clavier et souris du poste à étendre. [Reprise du profil et premier essai](docs/ASSISTANT.md#transition-entre-le-partage-des-entrées-et-rdp).

Pour le jeu, régler **Options → Jeu** et consulter [la mesure du débit Ethernet](docs/ASSISTANT.md#jouer-sur-le-câble-ethernet). Adapter le débit au réseau et à la fréquence de l’écran.

Le compagnon Python et Gio utilise une sonde et une politique de transport SSH en Rust. Calculatrice et Steam ont des traitements spécifiques. Les autres applications graphiques visibles sont résolues depuis les lanceurs du pair. Le lancement dépend du droit Waypipe et de la compatibilité de chaque programme. Voir [les prérequis et la recette](docs/ASSISTANT.md).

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
