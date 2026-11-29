from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models.enums import ConnectorType, MatchPhase, SurebetStatus
from app.models.event import Event
from app.models.market import Market
from app.models.operator import Operator
from app.models.quote import Quote
from app.models.surebet import Surebet
from app.services.surebet_detector import (
    detect_surebets_for_event_market,
    expire_stale_surebets,
    run_detection_tick,
)

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _setup(db_session):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    ops = {}
    for slug in ("det-a", "det-b", "det-c"):
        o = Operator(slug=slug, name=slug, connector_type=ConnectorType.SIMULATED)
        db_session.add(o)
        ops[slug] = o
    db_session.flush()
    event = Event(
        sport_slug="football", competition="Det Test", home_team="H", away_team="A", starts_at=NOW
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event, ops


def _add_quote(db_session, event, operator, selection, odds, age_seconds=5):
    q = Quote(
        event_id=event.id,
        operator_id=operator.id,
        market_slug="1x2",
        selection=selection,
        odds=Decimal(odds),
        fetched_at=NOW - timedelta(seconds=age_seconds),
    )
    db_session.add(q)
    db_session.commit()
    return q


def test_detects_arbitrage_across_best_odds_per_selection(db_session):
    event, ops = _setup(db_session)
    # Each operator offers a full, non-arbitrage market on its own...
    _add_quote(db_session, event, ops["det-a"], "1", "2.50")
    _add_quote(db_session, event, ops["det-a"], "X", "3.00")
    _add_quote(db_session, event, ops["det-a"], "2", "2.60")
    _add_quote(db_session, event, ops["det-b"], "1", "2.00")
    _add_quote(db_session, event, ops["det-b"], "X", "3.80")  # best for X
    _add_quote(db_session, event, ops["det-b"], "2", "2.00")
    _add_quote(db_session, event, ops["det-c"], "1", "2.00")
    _add_quote(db_session, event, ops["det-c"], "X", "2.00")
    _add_quote(db_session, event, ops["det-c"], "2", "4.20")  # best for 2

    surebet = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )

    assert surebet is not None
    assert surebet.status == SurebetStatus.DETECTED
    assert surebet.roi_percent > 0
    selections_used = {leg["selection"]: leg["operator_id"] for leg in surebet.legs}
    assert selections_used["1"] == str(ops["det-a"].id)
    assert selections_used["X"] == str(ops["det-b"].id)
    assert selections_used["2"] == str(ops["det-c"].id)


def test_no_surebet_when_best_odds_still_overround(db_session):
    event, ops = _setup(db_session)
    for selection, odds in [("1", "1.90"), ("X", "3.40"), ("2", "3.90")]:
        _add_quote(db_session, event, ops["det-a"], selection, odds)

    surebet = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )
    assert surebet is None
    assert db_session.query(Surebet).count() == 0


def test_existing_detected_surebet_expires_when_opportunity_disappears(db_session):
    event, ops = _setup(db_session)
    _add_quote(db_session, event, ops["det-a"], "1", "2.50")
    _add_quote(db_session, event, ops["det-b"], "X", "3.80")
    _add_quote(db_session, event, ops["det-c"], "2", "4.20")

    surebet = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )
    assert surebet.status == SurebetStatus.DETECTED
    surebet_id = surebet.id

    # The market moves: a fresher, worse quote replaces the old one for "1".
    _add_quote(db_session, event, ops["det-a"], "1", "1.50", age_seconds=1)

    result = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )
    assert result is None

    expired = db_session.get(Surebet, surebet_id)
    assert expired.status == SurebetStatus.INVALIDATED


def test_stale_quotes_are_rejected_and_mark_existing_as_stale(db_session):
    event, ops = _setup(db_session)
    _add_quote(db_session, event, ops["det-a"], "1", "2.50")
    _add_quote(db_session, event, ops["det-b"], "X", "3.80")
    _add_quote(db_session, event, ops["det-c"], "2", "4.20")
    surebet = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )
    surebet_id = surebet.id

    later = NOW + timedelta(seconds=120)
    result = detect_surebets_for_event_market(
        db_session, event.id, "1x2", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=later
    )
    assert result is None
    assert db_session.get(Surebet, surebet_id).status == SurebetStatus.STALE


def test_missing_market_definition_returns_none_without_raising(db_session):
    event, ops = _setup(db_session)
    _add_quote(db_session, event, ops["det-a"], "1", "2.50")
    result = detect_surebets_for_event_market(
        db_session, event.id, "handicap", min_roi_percent=Decimal("0"), max_quote_age_seconds=30, now=NOW
    )
    assert result is None


def test_run_detection_tick_isolates_per_pair_failures(db_session):
    event, ops = _setup(db_session)
    _add_quote(db_session, event, ops["det-a"], "1", "2.50")
    _add_quote(db_session, event, ops["det-b"], "X", "3.80")
    _add_quote(db_session, event, ops["det-c"], "2", "4.20")

    import uuid

    bogus_event_id = uuid.uuid4()  # will cause a lookup miss, handled gracefully
    result = run_detection_tick(
        db_session,
        touched_event_markets=[(bogus_event_id, "1x2"), (event.id, "1x2")],
        min_roi_percent=Decimal("0"),
        max_quote_age_seconds=30,
        now=NOW,
    )
    assert result.pairs_evaluated == 2
    assert result.surebets_active == 1


def test_expire_stale_surebets_marks_old_detected_rows(db_session):
    event, ops = _setup(db_session)
    old = Surebet(
        event_id=event.id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.PREMATCH,
        legs=[],
        implied_probability_sum=Decimal("0.9"),
        roi_percent=Decimal("10"),
        status=SurebetStatus.DETECTED,
        detected_at=NOW - timedelta(minutes=30),
        max_quote_age_seconds=30,
    )
    db_session.add(old)
    db_session.commit()

    expired_count = expire_stale_surebets(db_session, now=NOW, stale_after_seconds=60)
    db_session.commit()

    assert expired_count == 1
    db_session.refresh(old)
    assert old.status == SurebetStatus.EXPIRED
