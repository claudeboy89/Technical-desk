from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.connectors.execution.registry import get_simulator
from app.connectors.execution.simulator import ScenarioOutcome
from app.models.enums import ConnectorType, MatchPhase, SurebetStatus
from app.models.event import Event
from app.models.operator import Operator
from app.models.surebet import Surebet


def _make_surebet(db_session):
    now = datetime.now(timezone.utc)
    operators = []
    for slug in ("op-a", "op-b", "op-c"):
        operator = Operator(slug=slug, name=slug, connector_type=ConnectorType.SIMULATED)
        db_session.add(operator)
        operators.append(operator)
    db_session.flush()

    event = Event(
        sport_slug="football",
        competition="Liga API Test",
        home_team="Home",
        away_team="Away",
        starts_at=now,
    )
    db_session.add(event)
    db_session.flush()

    legs = [
        {
            "operator_id": str(operators[0].id),
            "selection": "1",
            "odds": "2.50",
            "fetched_at": (now - timedelta(seconds=5)).isoformat(),
        },
        {
            "operator_id": str(operators[1].id),
            "selection": "X",
            "odds": "3.80",
            "fetched_at": (now - timedelta(seconds=5)).isoformat(),
        },
        {
            "operator_id": str(operators[2].id),
            "selection": "2",
            "odds": "4.20",
            "fetched_at": (now - timedelta(seconds=5)).isoformat(),
        },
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
        max_quote_age_seconds=60,
    )
    db_session.add(surebet)
    db_session.commit()
    db_session.refresh(surebet)
    return surebet


def test_full_execution_flow_via_api(client, db_session):
    get_simulator()  # ensure the shared simulator defaults to ACCEPT

    surebet = _make_surebet(db_session)

    created = client.post(
        "/executions", json={"surebet_id": str(surebet.id), "capital": "1000000.00"}
    )
    assert created.status_code == 201
    execution_id = created.json()["id"]
    assert created.json()["status"] == "selected"

    validated = client.post(f"/executions/{execution_id}/validate")
    assert validated.status_code == 200
    assert validated.json()["status"] == "validating"
    assert validated.json()["revalidated_roi_percent"] is not None

    prepared = client.post(f"/executions/{execution_id}/prepare")
    assert prepared.status_code == 200
    assert prepared.json()["status"] == "prepared"
    assert len(prepared.json()["legs"]) == 3

    authorized = client.post(f"/executions/{execution_id}/authorize")
    assert authorized.status_code == 200
    assert authorized.json()["status"] == "authorized"

    bankroll_after_auth = client.get("/bankroll").json()
    assert Decimal(bankroll_after_auth["reserved_capital"]) == Decimal("1000000.00")

    submitted = client.post(f"/executions/{execution_id}/submit")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "completed"
    assert all(leg["status"] == "accepted" for leg in submitted.json()["legs"])

    bankroll_final = client.get("/bankroll").json()
    assert Decimal(bankroll_final["committed_capital"]) == Decimal("1000000.00")
    assert Decimal(bankroll_final["reserved_capital"]) == Decimal("0.00")

    fetched = client.get(f"/executions/{execution_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "completed"


def test_submit_without_authorization_is_rejected(client, db_session):
    surebet = _make_surebet(db_session)
    execution_id = client.post(
        "/executions", json={"surebet_id": str(surebet.id), "capital": "1000000.00"}
    ).json()["id"]
    client.post(f"/executions/{execution_id}/validate")
    client.post(f"/executions/{execution_id}/prepare")

    response = client.post(f"/executions/{execution_id}/submit")
    assert response.status_code == 409


def test_partial_execution_exposure_and_close_via_api(client, db_session):
    surebet = _make_surebet(db_session)
    execution_id = client.post(
        "/executions", json={"surebet_id": str(surebet.id), "capital": "1000000.00"}
    ).json()["id"]
    client.post(f"/executions/{execution_id}/validate")
    prepared = client.post(f"/executions/{execution_id}/prepare").json()
    client.post(f"/executions/{execution_id}/authorize")

    rejected_leg = next(leg for leg in prepared["legs"] if leg["selection"] == "X")
    simulator = get_simulator()

    # Compute the same deterministic idempotency key the server used.
    from app.services.execution_manager import _leg_idempotency_key

    key = _leg_idempotency_key(execution_id, rejected_leg["operator_id"], "X")
    simulator.set_scenario(key, ScenarioOutcome.REJECT)

    submitted = client.post(f"/executions/{execution_id}/submit")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "partial"

    exposure = client.get(f"/executions/{execution_id}/exposure").json()
    assert exposure["uncovered_selections"] == ["X"]

    reconciled = client.post(f"/executions/{execution_id}/reconcile")
    assert reconciled.status_code == 200
    assert reconciled.json()["exposure"]["uncovered_selections"] == ["X"]

    closed = client.post(f"/executions/{execution_id}/close-with-exposure")
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed_with_exposure"
