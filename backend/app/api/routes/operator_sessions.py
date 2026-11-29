import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.operator import Operator
from app.models.operator_session import OperatorSession
from app.models.user import User
from app.schemas.operator_session import OperatorSessionCreate, OperatorSessionRead
from app.services import operator_session_service

router = APIRouter(prefix="/operators/{operator_id}/session", tags=["operator-sessions"])


def _get_operator_or_404(db: Session, operator_id: uuid.UUID) -> Operator:
    operator = db.get(Operator, operator_id)
    if operator is None:
        raise HTTPException(status_code=404, detail="Operator not found")
    return operator


@router.put("", response_model=OperatorSessionRead)
def put_session(
    operator_id: uuid.UUID,
    payload: OperatorSessionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OperatorSession:
    """Stores (encrypted) this user's login material for this operator,
    replacing any previous one. The credential itself is never returned
    here or by any other endpoint — only a real, verified connector
    reads it back, server-side (section 12).
    """
    _get_operator_or_404(db, operator_id)
    session = operator_session_service.store_session(
        db, operator_id, user.id, payload.credentials, payload.expires_at
    )
    db.commit()
    db.refresh(session)
    return session


@router.get("", response_model=OperatorSessionRead)
def get_session(
    operator_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OperatorSession:
    _get_operator_or_404(db, operator_id)
    session = (
        db.query(OperatorSession)
        .filter(OperatorSession.operator_id == operator_id, OperatorSession.user_id == user.id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="No session stored for this operator")
    return session


@router.delete("", status_code=204)
def delete_session(
    operator_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _get_operator_or_404(db, operator_id)
    deleted = operator_session_service.delete_session(db, operator_id, user.id)
    db.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="No session stored for this operator")
