# Distribution privée

build.py prépare build/usr et le ZIP dans build avant copie vers dist par make package. Le spec empaquette cet arbre via make package.
user.py installe séparément sous ~/.local avec contrôle des empreintes. make dry-run affiche les chemins.
smoke.py exerce le cycle utilisateur dans un HOME temporaire. build et dist sont régénérables et ignorés par Git.

Le binaire Rust impose un RPM de l’architecture locale à partir de 0.2.0. Le manifeste SHA256SUMS cible le RPM courant et le ZIP. Le test utilisateur exerce check-host en simulation. session.py exécute le service construit et sa CLI en simulation sous dbus-run-session avec HOME et XDG temporaires. Lancer make check-session sur une machine autorisant les sockets Unix. Ce test indépendant de make check échoue explicitement si le courtier ne démarre pas.
