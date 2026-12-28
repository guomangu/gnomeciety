"""One pending public invitation per authenticated LAN peer, for ten minutes."""
import os
import secrets
import time

from . import core

READ = {"workspaces.list", "catalog.list"}


def eligible(permissions):
    return bool(READ.intersection(permissions))


def update(peer=None, invitation=None, token=None, verify=False):
    now = time.time()
    with core._db() as db:
        db.execute("CREATE TABLE IF NOT EXISTS invitations(peer TEXT PRIMARY KEY, "
                   "token TEXT, invitation TEXT, expires REAL)")
        db.execute("DELETE FROM invitations WHERE expires<=?", (now,))
        if peer is None:
            return [dict(peer=p, token=t, invitation=i) for p, t, i in
                    db.execute("SELECT peer,token,invitation FROM invitations ORDER BY peer")]
        if token is not None:
            if verify:
                row = db.execute("SELECT invitation FROM invitations WHERE peer=? AND token=?",
                                 (peer, token)).fetchone()
                core._require(row and row[0] == invitation, "STALE_INVITATION")
            else:
                db.execute("DELETE FROM invitations WHERE peer=? AND token=?", (peer, token))
        elif invitation is not None:
            db.execute("INSERT OR REPLACE INTO invitations VALUES(?,?,?,?)",
                       (peer, secrets.token_hex(16), invitation, now + 600))
        else:
            db.execute("DELETE FROM invitations WHERE peer=?", (peer,))


def receive(raw):
    from . import pairing
    peer = os.getenv("DD_PEER_ID", "")
    source = os.getenv("SSH_CONNECTION", "").split()
    core._require(core._id(peer) and eligible(core.peer_permissions()) and len(source) == 4, "DENIED")
    invitation = pairing._decode(raw)
    report = pairing._inspect(invitation)
    core._require(report["source"] == source[0], "SOURCE_MISMATCH")
    # The existing restricted key authenticates the sender. No permission
    # or authorized_keys change can occur through this endpoint.
    with core._edit(skip_unchanged=True) as config:
        core._require(eligible(config.get("peer_permissions", {}).get(peer, [])), "DENIED")
        update(peer, raw)
    return {"queued": True}
