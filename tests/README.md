# Validation hors ligne

Depuis la racine du projet, lancer `python3 -B -m unittest discover -s tests -v`.
`test_offline.py` crée une configuration XDG et une base SQLite temporaires par test.
Il exerce le pair JSON en mémoire, les tickets et le simulateur. Les réponses SSH
et la route sont simulées. `test_bus.py` couvre le contrat du compagnon.
Aucun résultat de cette suite ne valide le matériel, la capture ou un serveur SSH réel.
test_recovery.py contrôle les délais, la suspension et le retrait de la minuterie sans attente réelle.
