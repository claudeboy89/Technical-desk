"""Wires the Fase 3 arbitrage engine to live collected quotes: for one
event+market, picks the best currently-fresh odds per selection across
every operator and evaluates whether that combination is a safe,
executable arbitrage (section 5/6).

This never auto-creates an Execution — detection only maintains the
`surebets` table that the /opportunities endpoints read; selecting one
for execution is still a user action (section 8 Etapa 1).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import MatchPhase, SurebetStatus
from app.models.event import Event
from app.models.market import Market
from app.models.quote import Quote
from app.models.surebet import Surebet
from app.services.surebet_engine import SurebetLegInput, SurebetValidationError, evaluate_surebet


def _latest_quote_per_operator_selection(db: Session, event_id: uuid.UUID, market_slug: str) -> list[Quote]:
    quotes = (
        db.query(Quote)
        .filter(Quote.event_id == event_id, Quote.market_slug == market_slug)
        .order_by(Quote.fetched_at.desc())
        .all()
    )
    latest: dict[tuple[uuid.UUID, str], Quote] = {}
    for quote in quotes:
        key = (quote.operator_id, quote.selection)
        if key not in latest:  # already sorted desc, so first seen is freshest
            latest[key] = quote
    return list(latest.values())


def _best_quote_per_selection(quotes: list[Quote]) -> dict[str, Quote]:
    best: dict[str, Quote] = {}
    for quote in quotes:
        current = best.get(quote.selection)
        if current is None or Decimal(str(quote.odds)) > Decimal(str(current.odds)):
            best[quote.selection] = quote
    return best


def _expire_existing(db: Session, existing: Surebet | None, status: SurebetStatus) -> None:
    if existing is not None and existing.status == SurebetStatus.DETECTED:
        existing.status = status
        db.add(existing)


def detect_surebets_for_event_market(
    db: Session,
    event_id: uuid.UUID,
    market_slug: str,
    min_roi_percent: Decimal,
    max_quote_age_seconds: int,
    now: datetime,
) -> Surebet | None:
    market = db.query(Market).filter(Market.slug == market_slug).first()
    event = db.get(Event, event_id)
    if market is None or event is None:
        return None

    existing = (
        db.query(Surebet)
        .filter(
            Surebet.event_id == event_id,
            Surebet.market_slug == market_slug,
            Surebet.status == SurebetStatus.DETECTED,
        )
        .first()
    )

    best_quotes = _best_quote_per_selection(_latest_quote_per_operator_selection(db, event_id, market_slug))
    legs = [
        SurebetLegInput(
            operator_id=str(quote.operator_id),
            selection=selection,
            odds=Decimal(str(quote.odds)),
            fetched_at=quote.fetched_at,
        )
        for selection, quote in best_quotes.items()
    ]

    try:
        evaluation = evaluate_surebet(
            legs=legs,
            capital=Decimal("1"),
            required_selections=market.selections,
            now=now,
            max_quote_age_seconds=max_quote_age_seconds,
            min_roi_percent=min_roi_percent,
        )
    except SurebetValidationError as exc:
        status = SurebetStatus.STALE if exc.reason == "stale_quote" else SurebetStatus.INVALIDATED
        _expire_existing(db, existing, status)
        db.flush()
        return None

    legs_json = [
        {
            "operator_id": leg.operator_id,
            "selection": leg.selection,
            "odds": str(leg.odds),
            "quote_id": str(best_quotes[leg.selection].id),
            "fetched_at": best_quotes[leg.selection].fetched_at.isoformat(),
        }
        for leg in evaluation.legs
    ]
    match_phase = MatchPhase.LIVE if event.is_live else MatchPhase.PREMATCH

    if existing is not None:
        existing.legs = legs_json
        existing.implied_probability_sum = evaluation.implied_probability_sum
        existing.roi_percent = evaluation.roi_net_percent
        existing.match_phase = match_phase
        existing.detected_at = now
        existing.max_quote_age_seconds = max_quote_age_seconds
        db.add(existing)
        db.flush()
        return existing

    surebet = Surebet(
        event_id=event_id,
        sport_slug=event.sport_slug,
        market_slug=market_slug,
        match_phase=match_phase,
        legs=legs_json,
        implied_probability_sum=evaluation.implied_probability_sum,
        roi_percent=evaluation.roi_net_percent,
        status=SurebetStatus.DETECTED,
        detected_at=now,
        max_quote_age_seconds=max_quote_age_seconds,
    )
    db.add(surebet)
    db.flush()
    return surebet


@dataclass(frozen=True)
class DetectionResult:
    pairs_evaluated: int
    surebets_active: int
    errors: list[str]


def run_detection_tick(
    db: Session,
    touched_event_markets: list[tuple[uuid.UUID, str]],
    min_roi_percent: Decimal,
    max_quote_age_seconds: int,
    now: datetime,
) -> DetectionResult:
    surebets_active = 0
    errors: list[str] = []
    for event_id, market_slug in touched_event_markets:
        try:
            result = detect_surebets_for_event_market(
                db, event_id, market_slug, min_roi_percent, max_quote_age_seconds, now
            )
            if result is not None:
                surebets_active += 1
        except Exception as exc:  # noqa: BLE001 - one pair's failure must not stop the others
            errors.append(f"{event_id}/{market_slug}: {exc}")
    return DetectionResult(
        pairs_evaluated=len(touched_event_markets), surebets_active=surebets_active, errors=errors
    )


def expire_stale_surebets(db: Session, now: datetime, stale_after_seconds: int) -> int:
    """Expires DETECTED surebets that stopped being refreshed entirely
    (e.g. the agents covering that event went idle/paused), separate from
    the per-tick re-evaluation in detect_surebets_for_event_market.
    """
    cutoff = now - timedelta(seconds=stale_after_seconds)
    stale = (
        db.query(Surebet)
        .filter(Surebet.status == SurebetStatus.DETECTED, Surebet.detected_at < cutoff)
        .all()
    )
    for surebet in stale:
        surebet.status = SurebetStatus.EXPIRED
        db.add(surebet)
    return len(stale)
