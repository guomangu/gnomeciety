# Traduction anglaise

Les chaînes source sont en français. Vérifier avec `msgfmt --check en.po -o /dev/null`. Dans la copie à distribuer, compiler vers `locale/en/LC_MESSAGES/distributed-desktops.mo` à la racine de l’extension.

Depuis la racine, contrôler la couverture des modules de l’assistant et du menu avec
`xgettext --language=JavaScript --from-code=UTF-8 -k_ -o build/messages.pot extension/*.js`
puis `msgcmp extension/po/en.po build/messages.pot`.

Les appels de traduction de `errors.js` sont partagés entre les processus Shell et préférences. Inclure tous les modules JS lors de la vérification des chaînes avec xgettext et msgcmp.

Le catalogue propose « Normal · Waypipe » et « Compatibilité accrue · plein écran isolé sans MangoHud ». Vérifier aussi la traduction de la demande H.264 pour les images DMA-BUF compatibles, le diagnostic de vidéo indisponible et le retour à la ligne.

Les indications de capture distinguent le mode isolé (clic et Windows/Super) du mode direct (Super + Maj + F11). Inclure aussi les alertes de capture et la commande de retour au moniteur principal. Le titre technique utilisé pour confirmer le verrou KWin ne fait pas partie du catalogue.

Contrôler les actions de bascule globale et les mentions V-Shell ainsi que le compte des fenêtres propres à chaque bureau.

Après une généralisation des libellés, retirer les traductions obsolètes avec `msgattrib --no-obsolete` sur le catalogue fusionné. Contrôler également les noms de postes et d’applications propres à la recette.
