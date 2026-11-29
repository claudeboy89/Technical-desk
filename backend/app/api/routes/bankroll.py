from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.bankroll import Bankroll
from app.models.user import User
from app.schemas.bankroll import BankrollRead
from app.services.bankroll_service import get_or_create_bankroll

router = APIRouter(prefix="/bankroll", tags=["bankroll"])


@router.get("", response_model=BankrollRead)
def read_bankroll(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Bankroll:
    bankroll = get_or_create_bankroll(db, user.id)
    db.commit()
    db.refresh(bankroll)
    return bankroll
