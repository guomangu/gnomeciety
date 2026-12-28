# Distribution privée

build.py prépare build/usr et le ZIP dans build avant copie vers dist par make package. Le spec empaquette cet arbre via make package.
user.py installe séparément sous ~/.local avec contrôle des empreintes. make dry-run affiche les chemins.
smoke.py exerce le cycle utilisateur dans un HOME temporaire. build et dist sont régénérables et ignorés par Git.

Le binaire Rust impose un RPM de l’architecture locale à partir de 0.2.0. Le manifeste SHA256SUMS cible le RPM courant et le ZIP. Le test utilisateur exerce check-host en simulation. session.py exécute le service construit et sa CLI en simulation sous dbus-run-session avec HOME et XDG temporaires. Lancer make check-session sur une machine autorisant les sockets Unix. Ce test indépendant de make check échoue explicitement si le courtier ne démarre pas.

distributed-desktops-pair est installé à côté du lanceur avec un lien dans bin. Le mode client crée un profil de lecture. Le mode host vérifie l’empreinte saisie localement avant ajout d’une entrée SSH limitée. pair_smoke.py teste deux répertoires personnels temporaires et une clé éphémère, sans serveur. Le RPM 0.4.0 couvre les deux rôles.

En 0.5.0, make check-session contrôle aussi l’aperçu et la bascule de retour confirmée dans le service simulé sur bus privé. Le test s’arrête si la route annoncée n’est pas simulée.
