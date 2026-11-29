"""An execution belongs to the user who created it — another logged-in
user must not be able to see it, act on it, or even learn that it
exists (section 12: "Autorización por usuario").
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app
from app.models.market import Market


def _second_authenticated_client(email: str) -> TestClient:
    """A genuinely separate TestClient instance, logged in as a different
    user. `client` and a would-be `anon_client` parameter on the same
    test are the *same* underlying object (client is built from
    anon_client), so testing cross-user isolation needs its own client
    rather than reusing anon_client.
    """
    second = TestClient(app)
    second.post("/auth/register", json={"email": email, "password": "correct-password"})
    login = second.post("/auth/login", json={"email": email, "password": "correct-password"})
    second.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    return second


def _make_execution(client, db_session) -> str:
    from app.models.enums import ConnectorType, MatchPhase, SurebetStatus
    from app.models.operator import Operator
    from app.models.event import Event
    from app.models.surebet import Surebet

    # The /validate route always checks quote freshness against the real
    # wall clock (it has no way to accept an injected `now`), so these
    # quotes must be freshly timestamped, not pinned to an arbitrary date.
    now = datetime.now(timezone.utc)

    if db_session.query(Market).filter(Market.slug == "1x2").first() is None:
        db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))

    operators = []
    for i, slug in enumerate(["owner-test-a", "owner-test-b", "owner-test-c"]):
        operator = Operator(slug=slug, name=slug, connector_type=ConnectorType.SIMULATED)
        db_session.add(operator)
        operators.append(operator)
    db_session.flush()

    event = Event(
        sport_slug="football", competition="Ownership Test", home_team="H", away_team="A", starts_at=now
    )
    db_session.add(event)
    db_session.flush()

    legs = [
        {
            "operator_id": str(op.id),
            "selection": sel,
            "odds": odds,
            "fetched_at": (now - timedelta(seconds=5)).isoformat(),
        }
        for op, sel, odds in zip(operators, ["1", "X", "2"], ["2.50", "3.80", "4.20"])
    ]
    surebet = Surebet(
        event_id=event.id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.PREMATCH,
        legs=legs,
        implied_probability_sum=Decimal("0.90"),
        roi_percent=Decimal("10"),
        status=SurebetStatus.DETECTED,
        detected_at=now,
        max_quote_age_seconds=3600,
    )
    db_session.add(surebet)
    db_session.commit()

    created = client.post(
        "/executions", json={"surebet_id": str(surebet.id), "capital": "1000000.00"}
    )
    assert created.status_code == 201
    return created.json()["id"]


def test_another_user_cannot_see_your_execution(client, db_session):
    execution_id = _make_execution(client, db_session)

    other = _second_authenticated_client("other-user@example.com")
    response = other.get(f"/executions/{execution_id}")
    assert response.status_code == 404


def test_another_user_cannot_act_on_your_execution(client, db_session):
    execution_id = _make_execution(client, db_session)

    attacker = _second_authenticated_client("attacker@example.com")
    for action in ("validate", "prepare", "authorize", "submit", "cancel"):
        response = attacker.post(f"/executions/{execution_id}/{action}")
        assert response.status_code == 404, f"action {action} leaked execution ownership"


def test_another_user_does_not_see_it_in_their_list(client, db_session):
    execution_id = _make_execution(client, db_session)

    lister = _second_authenticated_client("lister@example.com")
    executions = lister.get("/executions").json()
    assert all(e["id"] != execution_id for e in executions)


def test_the_owner_can_still_see_and_act_on_their_own_execution(client, db_session):
    execution_id = _make_execution(client, db_session)

    assert client.get(f"/executions/{execution_id}").status_code == 200
    assert client.post(f"/executions/{execution_id}/validate").status_code == 200
