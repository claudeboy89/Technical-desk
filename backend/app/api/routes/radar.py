"""Radar: surfaces divergences among INTERNATIONAL reference bookmakers
(via The Odds API) for the user to manually cross-check against a real
Colombian operator's own quote before betting anything.

This is intentionally NOT part of the surebet/execution pipeline (see
app.models.radar_alert.RadarAlert docstring) — there is no "execute"
endpoint here, on purpose, and nothing here ever touches the Surebet or
Execution tables.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.connectors.radar.the_odds_api import RadarApiError, fetch_h2h_odds
from app.core.config import get_settings
from app.models.radar_alert import RadarAlert
from app.models.user import User
from app.schemas.radar import RadarAlertRead, RadarScanRequest, RadarScanResult
from app.services.radar_detector import detect

router = APIRouter(prefix="/radar", tags=["radar"])


@router.get("/alerts", response_model=list[RadarAlertRead])
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(RadarAlert).order_by(RadarAlert.detected_at.desc()).limit(100).all()


@router.post("/scan", response_model=RadarScanResult)
def scan(
    payload: RadarScanRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RadarScanResult:
    settings = get_settings()
    if not settings.the_odds_api_key:
        raise HTTPException(
            status_code=409,
            detail="THE_ODDS_API_KEY no está configurada — el radar está deshabilitado.",
        )

    try:
        events = fetch_h2h_odds(
            sport_key=payload.sport_key,
            bookmakers=payload.bookmakers,
            api_key=settings.the_odds_api_key,
        )
    except RadarApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    alerts: list[RadarAlert] = []
    for detection in detect(events):
        alert = RadarAlert(
            sport_key=detection.sport_key,
            competition=detection.competition,
            home_team=detection.home_team,
            away_team=detection.away_team,
            starts_at=detection.starts_at,
            legs=[
                {"bookmaker": leg.bookmaker, "selection": leg.selection, "odds": str(leg.odds)}
                for leg in detection.legs
            ],
            implied_probability_sum=detection.implied_probability_sum,
            roi_percent=detection.roi_percent,
            detected_at=now,
        )
        db.add(alert)
        alerts.append(alert)
    db.commit()
    for alert in alerts:
        db.refresh(alert)

    return RadarScanResult(events_checked=len(events), alerts_found=alerts)
