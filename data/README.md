# Intégration de session

Le fichier .ini enregistre la recherche du Shell. Le fichier principal .desktop ouvre les préférences.
Le lanceur GNOME facultatif org.example.DistributedDesktops1.Codex.desktop utilise TryExec et appelle /usr/bin/chatgpt avec --ozone-platform=wayland. Il ne change ni les associations de fichiers ni le lanceur d’origine.
Le service D-Bus active le compagnon via systemd utilisateur ou directement.
Le générateur remplace @BIN@ avec le chemin installé. Vérifier avec make check.
