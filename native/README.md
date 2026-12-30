# Capture du compositeur imbriqué

Le module privé ddpointer cible [KWin 6.8.4](https://github.com/KDE/kwin/blob/v6.8.4/src/backends/wayland/wayland_backend.h). Son identifiant Qt dépend de la version exacte de KWin. Son fichier JSON active le module dans le répertoire privé de la session isolée. Ne pas installer ce répertoire comme extension globale de Plasma.

Le compagnon et KWin vérifient chacun le PID et l’UID du pair par SO_PEERCRED. Une requête locale contient un booléen et un instant monotone en millisecondes. La boucle Qt rejette les paquets périmés ou mal formés. Le module appelle togglePointerLock et observe pointerLockChanged. Il suit la bascule manuelle Ctrl droit et le premier événement relatif par capture sans enregistrer de valeur de touche ou de déplacement. Les couches de rendu du backend reçoivent une région d’entrée vide au prochain commit de KWin. Le contrôleur GNOME assure aussi le routage immédiat lors d’un changement de couche.

Voir la [compilation](../packaging/README.md) et le [banc natif](../tests/kwin/README.md). Pour une nouvelle version de KWin, revoir l’interface privée, vérifier le nouvel en-tête et recompiler avec les paquets de développement correspondants.
