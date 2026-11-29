"""Secure storage for one user's login/session material with one
operator (section 8 Etapa 4: "gestionar las sesiones de los operadores
de manera segura", section 12: never store credentials in plain text).

This is generic plumbing a real execution or quote connector would use
to authenticate — it never interprets or validates the credential
fields itself (different operators need different ones: username/
password, an API key, a session cookie...), and it never hands the
decrypted payload back over the API; only a connector running
server-side calls get_decrypted_session.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.models.operator_session import OperatorSession


def _find(db: Session, operator_id: uuid.UUID, user_id: uuid.UUID) -> OperatorSession | None:
    return (
        db.query(OperatorSession)
        .filter(OperatorSession.operator_id == operator_id, OperatorSession.user_id == user_id)
        .first()
    )


def store_session(
    db: Session,
    operator_id: uuid.UUID,
    user_id: uuid.UUID,
    credentials: dict[str, str],
    expires_at: datetime | None = None,
) -> OperatorSession:
    """Encrypts and stores `credentials`, replacing any previous session
    this user had for this operator — there is only ever one at a time.
    """
    payload = encrypt_secret(json.dumps(credentials))
    session = _find(db, operator_id, user_id)
    if session is None:
        session = OperatorSession(operator_id=operator_id, user_id=user_id, encrypted_payload=payload)
    else:
        session.encrypted_payload = payload
        session.is_valid = True
    session.expires_at = expires_at
    session.last_validated_at = None
    db.add(session)
    db.flush()
    return session


def get_decrypted_session(
    db: Session, operator_id: uuid.UUID, user_id: uuid.UUID
) -> dict[str, str] | None:
    """For use by a real connector only — never exposed through the API.
    Returns None if there is no valid, unexpired session on file.
    """
    session = _find(db, operator_id, user_id)
    if session is None or not session.is_valid:
        return None
    if session.expires_at is not None and session.expires_at < datetime.now(session.expires_at.tzinfo):
        return None
    return json.loads(decrypt_secret(session.encrypted_payload))


def invalidate_session(db: Session, operator_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Marks the session unusable without deleting it — e.g. once a
    connector detects the operator rejected it. Returns False if there
    was nothing to invalidate.
    """
    session = _find(db, operator_id, user_id)
    if session is None:
        return False
    session.is_valid = False
    db.add(session)
    db.flush()
    return True


def delete_session(db: Session, operator_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Forgets the credential entirely, at the user's request."""
    session = _find(db, operator_id, user_id)
    if session is None:
        return False
    db.delete(session)
    db.flush()
    return True
