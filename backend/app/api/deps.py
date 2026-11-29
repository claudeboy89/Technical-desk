import uuid

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import User

__all__ = ["get_db", "get_current_user"]

# No login/JWT flow exists yet (deferred from Fase 2). Every request is
# attributed to this single dev user until real authentication is built —
# this is a placeholder identity, not a security boundary.
_DEV_USER_EMAIL = "dev@surebet-scanner.local"


def get_current_user(db: Session = Depends(get_db)) -> User:
    user = db.query(User).filter(User.email == _DEV_USER_EMAIL).first()
    if user is None:
        user = User(
            email=_DEV_USER_EMAIL,
            hashed_password=hash_password(uuid.uuid4().hex),
            full_name="Dev User",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user
