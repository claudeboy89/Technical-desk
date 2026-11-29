"""Registration and login (section 12: "Autenticación segura"). Kept
separate from app.api.deps.get_current_user, which only validates an
already-issued token — this module is where a credential is first
checked against a stored password hash.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User


class EmailAlreadyRegisteredError(Exception):
    pass


def register_user(
    db: Session, email: str, password: str, full_name: str | None = None
) -> User:
    if db.query(User).filter(User.email == email).first() is not None:
        raise EmailAlreadyRegisteredError(email)
    user = User(email=email, hashed_password=hash_password(password), full_name=full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Returns the user if the email/password pair is valid and the
    account is active, else None — callers decide how to respond
    (section 9/12 principle: never reveal *which* part was wrong).
    """
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user
