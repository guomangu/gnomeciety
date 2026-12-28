export function describeError(error, _) {
    const code = error.message;
    const messages = {
        WAYPIPE_INVITATION_REQUIRED: _('Envoyez une invitation avec Waypipe puis acceptez-la sur le poste distant dans « Invitations et accès entrants ». Waypipe donne un accès shell complet.'),
        WAYPIPE_KEY_MISSING: _('Choisissez la clé privée Waypipe existante dans le profil ou créez une invitation avec Waypipe.'),
        CONTROL_KEY_MISSING: _('Ouvrez le profil et sélectionnez la clé privée de contrôle déjà autorisée sur le poste distant.'),
        PAIR_WAYPIPE_FIRST: _('Ouvrez « Créer une invitation » et activez « Inclure Waypipe ». Vérifiez les droits avant de continuer.'),
        APP_NOT_FOUND: _('Vérifiez que l’application est installée sur le poste distant puis rechargez le catalogue.'),
        UNSUPPORTED_APP: _('Cette entrée nécessite un terminal ou une commande incompatible. Vérifiez aussi la version du compagnon distant.'),
        AMBIGUOUS_PROFILE: _('Plusieurs profils Remmina correspondent. Ouvrez celui du bon écran manuellement.'),
        SESSION_LOCKED: _('Déverrouillez le poste distant.'),
        BRIDGE_UNAVAILABLE: _('Activez Ordinateurs sur le poste distant.'),
        WAYPIPE_START_FAILED: _('Vérifiez la session Wayland locale et lancez « Tester Waypipe » avant de réessayer.'),
        PEER_UPGRADE_REQUIRED: _('Mettez à jour le compagnon sur le poste distant puis relancez le test.'),
        DENIED: _('Accès refusé. Vérifiez les autorisations du profil local et les accès entrants sur le poste distant.'),
        PROFILE_CHANGED: _('Le profil a changé. Actualisez les ordinateurs puis relancez le test.'),
        NO_SUPPORTED_APP: _('Vérifiez sur le poste distant Calculatrice GNOME avec dbus-run-session ou Steam avec Xwayland Satellite.'),
        LOCAL_WAYPIPE_MISSING: _('Vérifiez Waypipe et la session Wayland locale.'),
        REMOTE_WAYPIPE_MISSING: _('Installez Waypipe sur le poste distant.'),
        WAYPIPE_SSH_FAILED: _('Vérifiez la clé Waypipe et la version du compagnon distant.'),
        SSH_AUTH_DENIED: _('Authentification SSH refusée. Vérifiez le compte et la clé autorisée sur l’autre poste.'),
        SSH_REFUSED: _('Connexion refusée. Vérifiez que le service SSH écoute sur l’autre poste.'),
        HOST_OFFLINE: _('Poste injoignable. Vérifiez son alimentation, le câble et la route privée.'),
        HOST_KEY_CHANGED: _('Identité SSH modifiée. Comparez les empreintes avant de réessayer.'),
        PREREQUISITES: _('Vérifiez les prérequis de connexion.'),
        BACKEND_MISSING: _('Vérifiez le compagnon et l’extension sur les deux postes.'),
        UNKNOWN_OUTCOME: _('Résultat inconnu. Vérifiez le poste distant avant de réessayer.'),
        INVALID_MESSAGE: _('Réponse du compagnon invalide. Vérifiez les versions installées.'),
        MISSING_PERMISSIONS: _('Vérifiez les droits sur le poste distant.'),
        INVALID_CONFIG: _('Le compagnon a refusé la configuration. Vérifiez les profils enregistrés.'),
        ROUTE_MISMATCH: _('Vérifiez le réseau privé et son interface.'),
        HOST_EXISTS: _('Cet identifiant existe déjà.'),
        HOST_NOT_CONFIGURED: _('Rechargez la liste des ordinateurs.'),
    };
    return messages[code] ?? (/^[A-Z_]+$/.test(code) ? code :
        _('Impossible de joindre le compagnon. Vérifiez son installation.'));
}
