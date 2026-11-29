import uuid
from datetime import datetime, timezone

from app.models.enums import MatchPhase, SurebetStatus
from app.models.event import Event
from app.models.surebet import Surebet


def _make_event(db_session) -> Event:
    event = Event(
        sport_slug="football",
        competition="Liga Test",
        home_team="Home",
        away_team="Away",
        starts_at=datetime.now(timezone.utc),
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def test_opportunities_filtered_by_phase(client, db_session):
    event = _make_event(db_session)

    prematch = Surebet(
        event_id=event.id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.PREMATCH,
        legs=[{"operator_id": str(uuid.uuid4()), "selection": "1", "odds": 2.1}],
        implied_probability_sum=0.95,
        roi_percent=5.26,
        status=SurebetStatus.DETECTED,
        detected_at=datetime.now(timezone.utc),
    )
    live = Surebet(
        event_id=event.id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.LIVE,
        legs=[{"operator_id": str(uuid.uuid4()), "selection": "X", "odds": 3.4}],
        implied_probability_sum=0.97,
        roi_percent=3.09,
        status=SurebetStatus.DETECTED,
        detected_at=datetime.now(timezone.utc),
    )
    db_session.add_all([prematch, live])
    db_session.commit()

    assert len(client.get("/opportunities").json()) == 2
    assert len(client.get("/opportunities/prematch").json()) == 1
    assert len(client.get("/opportunities/live").json()) == 1

    filtered = client.get("/opportunities", params={"min_roi_percent": 4}).json()
    assert len(filtered) == 1
    assert filtered[0]["match_phase"] == "prematch"


def test_opportunities_include_event_details(client, db_session):
    """The UI needs to know which match a surebet is for, not just its
    sport/market slugs — see app/schemas/surebet.py EventSummary.
    """
    event = _make_event(db_session)
    surebet = Surebet(
        event_id=event.id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.PREMATCH,
        legs=[{"operator_id": str(uuid.uuid4()), "selection": "1", "odds": 2.1}],
        implied_probability_sum=0.95,
        roi_percent=5.26,
        status=SurebetStatus.DETECTED,
        detected_at=datetime.now(timezone.utc),
    )
    db_session.add(surebet)
    db_session.commit()

    opportunities = client.get("/opportunities").json()
    assert opportunities[0]["event"]["home_team"] == "Home"
    assert opportunities[0]["event"]["away_team"] == "Away"
    assert opportunities[0]["event"]["competition"] == "Liga Test"
