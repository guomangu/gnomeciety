# Ordinateurs · GNOME Shell 51

`extension.js` présente les hôtes, leurs applications et leurs bureaux. Les appels passent par le bus de session. Les profils graphiques et la source choisie dans `prefs.js` s’appliquent à toutes les cibles et restent soumis à la politique du compagnon. En simulation, saisir `isolated`. Sur matériel, vérifier la source et sa correspondance avec `validated_source` avant utilisation. Le sélecteur externe demande une connexion et une déconnexion manuelles.

`bridge.js` exporte sur org.gnome.Shell le pont Bridge1 pour la session utilisateur déverrouillée. Le partage et le changement de bureau nécessitent chacun un accord local. Les applications du même utilisateur sur le bus peuvent appeler ce pont. L’index ne sert qu’à nommer le bureau. La session, la révision et les identifiants changent pour empêcher une activation périmée.

Vérifier chaque module avec `node --check`, puis compiler [les réglages](schemas/README.md) et [les traductions](po/README.md) dans la copie destinée au paquet. En session GNOME 51 de test, vérifier le clavier, les refus par défaut, la suppression d’un bureau, le verrouillage et vingt cycles de désactivation.
