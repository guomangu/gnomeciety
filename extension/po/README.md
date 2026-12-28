# Traduction anglaise

Les chaînes source sont en français. Vérifier avec `msgfmt --check en.po -o /dev/null`. Dans la copie à distribuer, compiler vers `locale/en/LC_MESSAGES/distributed-desktops.mo` à la racine de l’extension.

Depuis la racine, contrôler la couverture des modules de l’assistant et du menu avec
`xgettext --language=JavaScript --from-code=UTF-8 -k_ -o build/messages.pot extension/*.js`
puis `msgcmp extension/po/en.po build/messages.pot`.
