# Keep the locally built stripped ELF byte-identical to its published SHA-256.
%global __brp_strip_comment_note %{nil}
Name: distributed-desktops
Version: 0.12.39
Release: 1%{?dist}
# Last split release was 0.12.23. Retire only older packages.
Obsoletes: distributed-desktops-companion < 0.12.24-1
Summary: Extension Ordinateurs et compagnon de session pour GNOME 51
License: LicenseRef-Private AND GPL-3.0-or-later
Requires: bubblewrap, gtk4, libadwaita, python3-cairo, gnome-shell, python3 >= 3.11, python3-gobject, openssh-clients, iproute, waypipe, dbus-daemon, procps-ng

Requires: remmina, remmina-plugins-rdp
Suggests: kwin, pipewire-gstreamer, gstreamer1-plugin-gtk4, xdg-desktop-portal-gnome

%description
Extension GNOME Shell, compagnon, outils de contrôle et service utilisateur
réunis dans un seul paquet pour les deux postes.

%install
mkdir -p %{buildroot}/usr
cp -a "%{stage}/." %{buildroot}/usr/

%changelog
* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.39-1
- Restore input and extended displays after a remote reboot without restarting the sender.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.38-1
- Check actual pointer entry and outer edges, preserve app-grid clicks and handle Codex scale changes.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.37-1
- Preserve O-Tiling workspaces and virtual panel position across hotplug.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.36-1
- Separate displaced virtual monitor windows and preserve existing workspaces.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.35-1
- Restore approved displays, monitor arrangements and Waypipe applications per host.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.34-1
- Drain input capture before RDP and resume the selected profile after monitor removal.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.33-1
- Add private KWin pointer lock control and opt-in capture for isolated Steam.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.32-1
- Reconnect input after remote suspension or reboot and require Remmina with RDP support.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.31-1
- Keep automatic input startup pending until the paired LAN desktop is ready and unlocked.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.30-1
- Enable input startup directly from a known layout or after a successful connection.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.29-1
- Preserve input sessions across shell navigation and restore portal grants per peer.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.28-1
- Group actions under each computer and load authorized LAN desktops by default.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.27-1
- Start input reception on demand for fully paired LAN peers.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.26-1
- Open the input layout window directly and include the isolated Lan Mouse engine.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.25-1
- Remember trusted input profiles and retry delayed startup connections.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.24-1
- Ship one RPM and replace the former companion package on upgrade.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.23-1
- Add opt-in input sharing through isolated Lan Mouse workers over SSH.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.22-1
- Open the matching Remmina profile and relay an existing window via Waypipe.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.21-1
- Follow fullscreen output changes and refresh pointer routing in isolated games.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.20-1
- Confine isolated windows during fullscreen transitions.

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.19-1
- Adapter les bureaux isolés à la définition et à l’échelle de la sortie active

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.18-1
- Limiter les débordements X11 du jeu isolé sur le poste distant

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.17-1
- Demander la capture au relâchement du clic et réajuster le jeu isolé entre écrans

* Wed Dec 30 2026 Projet local <codex@localhost> - 0.12.16-1
- Demander H.264 dans les deux modes et attester KWin via son processus enfant

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.15-1
- Deux lancements par application, normal et plein écran isolé sans MangoHud

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.14-1
- Bureaux isolés pour les applications Waypipe et profils fournis par le compagnon

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.13-1
- Cibler la capture au clic sur la session KWin isolée du jeu

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.12-1
- Distinguer la capture KWin des barrières de souris du mode direct

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.11-1
- Clarifier le plein écran isolé et ajuster les fenêtres flottantes après dépôt

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.10-1
- Sortie Wayland imbriquée facultative pour le jeu et retrait du découpage

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.9-1
- Adapter le plein écran de Borderlands 2 au moniteur courant du Dell

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.8-1
- Profils de jeu, protection du pointeur et essai temporaire sans dalle interne

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.7-1
- Ajustement au dépôt et diagnostic du lancement Steam 49520

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.6-1
- Récupération des barres de titre hors écran sur bureau étendu

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.5-1
- Diagnostic du jeu et essai sans MangoHud

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.4-1
- Mode fenêtré, détection du jeu et centrage sur moniteur virtuel

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.3-1
- Commandes de fenêtre sur écran virtuel et relance de Steam sur confirmation

* Tue Dec 29 2026 Projet local <codex@localhost> - 0.12.2-1
- Diagnostic du Shell, coin actif multi-écran et démarrage Steam

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.12.1-1
- Déléguer le placement automatique des fenêtres Waypipe à O-Tiling actif

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.12.0-1
- Adapter les fenêtres Waypipe à la zone utile de chaque écran

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.11.1-1
- Stabiliser le survol et afficher Remmina en plein écran après connexion

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.11.0-1
- Reconnexion RDP, disposition et navigation du catalogue

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.10.0-1
- Cadence du jeu, vidéo Waypipe, débit Ethernet et accord écran persistant

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.9.0-1
- Accord RDP, applications du catalogue et intégration Activités facultative

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.8.0-1
- Menu rapide, disposition des écrans et déplacement de fenêtre

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.7.2-1
- Correction du signal de visibilité StScrollView dans le Shell

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.7.1-1
- Défilement du catalogue, connexion guidée et erreurs contextualisées

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.7.0-1
- Activités, disposition des écrans et diagnostic Waypipe

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.6.1-1
- Import des bureaux LAN et reprise automatique du contrôle après reconnexion.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.6.0-1
- Appairage graphique, invitations, contrôle Waypipe et bureaux hybrides.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.5.4-1
- Retour confirmé au bureau précédent depuis le menu GNOME.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.5.3-1
- Validation des profils SSH dans les préférences GNOME.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.5.2-1
- Identité locale dans les préférences GNOME et la commande identity.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.5.1-1
- Vérification des versions du client, du pair et du paquet installé.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.5.0-1
- Bascule de bureau confirmée et gestion ciblée des autorisations.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.4.1-1
- Diagnostic du pont GNOME et erreurs de session distinctes.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.4.0-1
- Préférences GNOME et premier appairage en lecture seule.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.3.0-1
- Préparation du transport OpenSSH et vérification des prérequis du pair.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.2.0-1
- Diagnostic natif Rust et test sur bus privé.

* Mon Dec 28 2026 Projet local <codex@localhost> - 0.1.0-1
- Première version expérimentale privée.

%files
/usr/share/doc/distributed-desktops
/usr/share/licenses/distributed-desktops
/usr/bin/distributed-desktops
/usr/bin/distributed-desktops-pair
/usr/libexec/distributed-desktops
/usr/lib/systemd/user/distributed-desktops.service
/usr/share/gnome-shell/extensions/%{extension_uuid}
/usr/share/gnome-shell/search-providers/org.example.DistributedDesktops1.ini
/usr/share/applications/org.example.DistributedDesktops1.desktop
/usr/share/applications/org.example.DistributedDesktops1.Codex.desktop
/usr/share/dbus-1/services/org.example.DistributedDesktops1.service
