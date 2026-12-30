# Installer sur Ultramarine 45, GNOME 51 sous Wayland

Le RPM Ordinateurs contient la gestion des fenêtres et de la barre virtuelle. Le [correctif expérimental de Mutter](packaging/README.md#mutter-512-sur-fedora-45) est distribué séparément pour le poste qui crée le moniteur virtuel.

Pour vérifier la version, [tester le passage du pointeur](docs/PARTAGE_ENTREES.md) après ouverture des deux sessions. L’entrée **Codex (Wayland)** est disponible si le client ChatGPT est installé dans /usr/bin. Voir [le mode de démarrage](docs/ASSISTANT.md#codex-sur-un-bureau-à-échelles-différentes).

Après mise à jour, vérifier [la reprise quand un seul poste redémarre](docs/ASSISTANT.md#redémarrage-du-seul-poste-distant). Une ancienne association disparue doit être recréée une fois depuis le menu.

## Installation avec DNF

Sur chaque poste Ultramarine 45 x86_64 sous GNOME 51, téléchargez le même RPM. Depuis son dossier, fermez les partages en cours puis lancez cette commande pour installer ou mettre à jour Ordinateurs.

```sh
sudo dnf install ./distributed-desktops-0.12.39-1.um45.x86_64.rpm
```

DNF exige Waypipe, Bubblewrap, Remmina et son module RDP (`remmina-plugins-rdp`) sur chaque poste. Il installe les dépendances manquantes depuis les dépôts activés ou refuse la transaction si elles sont introuvables. L’extension contrôle ensuite les outils selon la fonction utilisée, sans inventaire complet au démarrage.

Fermez puis rouvrez la session GNOME. Activez **Ordinateurs** dans Extensions si nécessaire. Le RPM installe ensemble l’extension, le service utilisateur, le compagnon et les outils d’appairage. Les permissions et les profils restent personnels. Le moteur Lan Mouse est fourni en copie privée dans le RPM. Aucun lancement séparé n’est nécessaire. Le RPM privé est non signé. Vérifiez sa provenance et son empreinte.

**Migration depuis le compagnon seul.** DNF remplace automatiquement `distributed-desktops-companion` des versions précédentes. Si vous aviez aussi installé le ZIP dans votre compte, sa copie peut masquer celle du système. Sauvegardez uniquement cette extension personnelle hors des dossiers GNOME Shell avant la reconnexion. Le bloc suivant déplace les éventuelles copies active et en attente dans un dossier de sauvegarde unique, sans toucher aux profils ni aux réglages. Ignorez cette étape si vous aviez uniquement le RPM complet.

```sh
(
    set -eu
    uuid=distributed-desktops@example.org
    data="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell"
    backup=
    for sub in extensions extension-updates
    do
        path="$data/$sub/$uuid"
        if test -e "$path" || test -L "$path"
        then
            if test -z "$backup"
            then
                backup=$(mktemp -d "$HOME/Ordinateurs-sauvegarde.XXXXXXXX")
                echo "$backup"
            fi
            mv -- "$path" "$backup/$sub"
        fi
    done
)
```

## Installation depuis les sources

Pour créer le RPM, [préparer le moteur vérifié](packaging/README.md) avant la construction.

Dans les exemples, Dell désigne le poste d’affichage et Acer le poste distant. Remplacer les noms, comptes, adresses et interfaces fictifs par ceux des deux postes. Lancer les commandes du projet à la racine du dépôt.

[Assistant GNOME, mise à jour et premier lancement Waypipe](docs/ASSISTANT.md)

Pour le premier essai à deux postes, suivre les [commandes Dell et Acer](docs/CONNEXION.md). Le RPM installe aussi distributed-desktops-pair. L’extension propose Options → Gérer les ordinateurs pour ajouter, modifier et tester les profils.
Pour mettre à jour deux postes déjà associés, suivre [la recette de bascule](docs/BASCULE.md) sans renouveler les clés.

Les commandes DNF nécessitent un administrateur. Les paquets présents sont conservés par DNF. Aucun pilote, service réseau ou VPN à activer pour la simulation.

```sh
# Compagnon et Shell des deux côtés
sudo dnf install python3 python3-gobject glib2 gjs gtk4 libadwaita gnome-shell iproute openssh-clients waypipe dbus-daemon procps-ng bubblewrap remmina remmina-plugins-rdp
# Sur le poste d’affichage, pour les bureaux isolés et la compatibilité X11
sudo dnf install kwin xwayland-satellite
# Sur le poste distant
sudo dnf install openssh-server gnome-calculator xwayland-satellite xorg-x11-server-Xwayland
# Pour construire, tester et empaqueter depuis les sources
sudo dnf install make gettext rpm-build cpio nodejs desktop-file-utils rust cargo gcc rustfmt clippy
# Sondes X11 et VA-API facultatives
sudo dnf install xdpyinfo libva-utils xprop
```

Rust et Cargo compilent la sonde native hors ligne avec le verrou Cargo.lock. Le RPM contient le binaire compilé. Aucun paquet pip requis par l’application. Le SDK MCP du framework se prépare séparément depuis sa racine avec `python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`.

Pour disposer des [deux choix du catalogue](docs/ASSISTANT.md#bureau-isolé-par-application), mettre à jour le compagnon et l’extension du poste d’affichage, puis fermer et rouvrir la session GNOME. Vérifier que les deux versions affichées dans **Mon identité** sont identiques.

Pour activer la correction X11 du jeu isolé, [mettre à jour les deux postes en 0.12.39](docs/ASSISTANT.md#installer-le-même-rpm-sur-les-deux-postes), rouvrir les deux sessions GNOME et relancer le jeu en compatibilité accrue.

## Choisir un mode d’installation

Le RPM est préférable pour rendre la commande accessible aux connexions SSH non interactives. Éviter de superposer RPM, copie utilisateur et ZIP. Depuis le dépôt construit

```sh
(cd dist && sha256sum -c SHA256SUMS)
rpm -qpl dist/distributed-desktops-0.12.39-1*.rpm
make install-rpm && make check-rpm
```

make install-rpm utilise le RPM déjà construit pour cette version et cette architecture, vérifie son empreinte puis lance DNF avec les dépôts désactivés pour cette transaction et contrôle la version réellement exécutée. Si une dépendance manque, relancer avec `DD_DNF_ONLINE=1 make install-rpm` lorsque les dépôts sont disponibles. Si DNF annonce qu’une mise à jour en attente sera invalidée, terminer cette mise à jour avant de poursuivre pour la conserver. `make check-rpm` est en lecture seule. En cas d’erreur, voir [le contrôle des versions](docs/BASCULE.md#contrôle-des-versions). Après mise à jour d’un service actif, le redémarrer dans la session utilisateur.

Pour une copie personnelle sans privilèges, lancer `make dry-run`, puis `make install-user`. Les fichiers vont sous ~/.local, modes 644 et 755 pour les exécutables. Vérifier que ~/.local/bin est dans le PATH de la session et du shell SSH distant. La mise à jour répète la même commande et refuse les fichiers modifiés. Le ZIP de préparation au store reste dans `build/`. Ne le superposez pas au RPM.

Fermer et rouvrir la session de test après installation. Sur chaque poste

```sh
systemctl --user daemon-reload
systemctl --user restart distributed-desktops.service
gnome-extensions enable distributed-desktops@example.org
distributed-desktops hosts list
```

Aucune machine par défaut. Poursuivre avec le [guide](docs/README.md). Pour tester le menu sans hôte réel, utiliser une session de test distincte, arrêter le service puis lancer `DD_SIMULATE=1 distributed-desktops daemon` au premier plan. Quitter avec Ctrl+C avant de relancer le service.

## Retour arrière

1. Désactiver l’indicateur avec `gnome-extensions disable distributed-desktops@example.org`.
2. Sauvegarder le travail, déconnecter les vues dans leurs clients natifs et fermer les applications Waypipe depuis leur interface. Arrêter le compagnon avec `systemctl --user stop distributed-desktops.service`.
3. Selon le mode choisi, utiliser `make uninstall-user`, `sudo dnf remove distributed-desktops` ou `gnome-extensions uninstall distributed-desktops@example.org`. Relire les unités avec `systemctl --user daemon-reload`. Les réglages sont conservés. Pour repartir à zéro, déplacer uniquement le config.json du projet dans une sauvegarde privée et réinitialiser ses préférences dans GNOME. Ne toucher à aucun profil tiers.

## Contrôles sans installation depuis le terminal GNOME du Dell

```sh
make native
mkdir -p build
./distributed-desktops doctor --json --route 10.23.45.20 enp1s0 | tee build/diagnostic-dell.json
make check-session
```

Adapter l’adresse et l’interface si le câblage change. Le fichier local ignoré par Git ne contient ni adresse ni nom d’interface. Les champs carrier et speed_mbps indiquent le lien physique. Une route indisponible reste indéterminée. Le test isolé lance deux hôtes simulés et un bus temporaire, sans toucher au Shell. Il ne teste ni le serveur SSH Acer ni les flux vidéo.

## Vérifier un pair configuré

Depuis le dépôt construit, exécuter `./distributed-desktops check-host acer`. Le contrôle local ne contacte pas le pair. Il vérifie les outils, les métadonnées des identités, la présence d’une entrée dans le known_hosts personnel, la politique native et la route. Les fichiers d’identité attendus appartiennent au compte courant avec droits privés. Le résultat listed indique une entrée existante, sans certifier son authenticité.

Après vérification indépendante de l’empreinte, installation du compagnon et configuration des deux postes suivant le [guide](docs/README.md), `./distributed-desktops check-host acer --connect` envoie uniquement hello et status sur le canal SSH de contrôle. Il compare les capacités déclarées aux droits demandés. Le code 2 indique un prérequis manquant ou un refus. Aucune clé créée, aucune application lancée. Une réponse positive ne valide ni la seconde clé Waypipe ni la capture. DD_SIMULATE=1 est réservé aux essais fictifs.
