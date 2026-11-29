import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_db
from app.models.enums import MatchPhase, SurebetStatus
from app.models.surebet import Surebet
from app.models.user import User
from app.schemas.surebet import SurebetRead

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


def _query(
    db: Session,
    match_phase: MatchPhase | None,
    sport_slug: str | None,
    min_roi_percent: float | None,
    operator_id: uuid.UUID | None,
):
    q = (
        db.query(Surebet)
        .options(joinedload(Surebet.event))
        .filter(Surebet.status == SurebetStatus.DETECTED)
    )
    if match_phase is not None:
        q = q.filter(Surebet.match_phase == match_phase)
    if sport_slug is not None:
        q = q.filter(Surebet.sport_slug == sport_slug)
    if min_roi_percent is not None:
        q = q.filter(Surebet.roi_percent >= min_roi_percent)
    if operator_id is not None:
        # legs is a JSON list of {"operator_id": "...", ...}; filtering is
        # done in Python since operator_id is not a native JSON column type.
        q = q.order_by(Surebet.roi_percent.desc())
        return [
            s
            for s in q.all()
            if any(leg.get("operator_id") == str(operator_id) for leg in s.legs)
        ]
    return q.order_by(Surebet.roi_percent.desc()).all()


@router.get("", response_model=list[SurebetRead])
def list_opportunities(
    sport_slug: str | None = None,
    min_roi_percent: float | None = Query(None, ge=0),
    operator_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Surebet]:
    return _query(db, None, sport_slug, min_roi_percent, operator_id)


@router.get("/prematch", response_model=list[SurebetRead])
def list_prematch_opportunities(
    sport_slug: str | None = None,
    min_roi_percent: float | None = Query(None, ge=0),
    operator_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Surebet]:
    return _query(db, MatchPhase.PREMATCH, sport_slug, min_roi_percent, operator_id)


@router.get("/live", response_model=list[SurebetRead])
def list_live_opportunities(
    sport_slug: str | None = None,
    min_roi_percent: float | None = Query(None, ge=0),
    operator_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Surebet]:
    return _query(db, MatchPhase.LIVE, sport_slug, min_roi_percent, operator_id)
