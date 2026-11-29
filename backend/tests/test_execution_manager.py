import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.connectors.execution.simulator import ScenarioOutcome, SimulatedExecutionConnector
from app.models.enums import ConnectorType, ExecutionLegStatus, ExecutionStatus, MatchPhase, SurebetStatus
from app.models.event import Event
from app.models.operator import Operator
from app.models.surebet import Surebet
from app.models.user import User
from app.services import bankroll_service, execution_manager
from app.services.execution_manager import ExecutionStateError
from app.services.surebet_engine import SurebetValidationError

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
SELECTIONS = ["1", "X", "2"]
HAPPY_ODDS = {"1": "2.50", "X": "3.80", "2": "4.20"}


class CountingConnector:
    """Wraps a SimulatedExecutionConnector and counts place_bet calls per
    idempotency_key, so tests can assert a leg is never submitted twice.
    """

    def __init__(self, inner: SimulatedExecutionConnector):
        self.inner = inner
        self.place_bet_calls: dict[str, int] = {}

    def place_bet(self, request):
        self.place_bet_calls[request.idempotency_key] = (
            self.place_bet_calls.get(request.idempotency_key, 0) + 1
        )
        return self.inner.place_bet(request)

    def check_bet_status(self, idempotency_key):
        return self.inner.check_bet_status(idempotency_key)


@pytest.fixture()
def env(db_session):
    user = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x")
    db_session.add(user)
    db_session.flush()

    operators = {}
    for slug in ("a", "b", "c"):
        operator = Operator(slug=slug, name=slug.upper(), connector_type=ConnectorType.SIMULATED)
        db_session.add(operator)
        db_session.flush()
        operators[slug] = operator

    event = Event(
        sport_slug="football",
        competition="Liga Test",
        home_team="Home",
        away_team="Away",
        starts_at=NOW,
    )
    db_session.add(event)
    db_session.flush()
    db_session.commit()

    return {"user": user, "operators": operators, "event": event}


def _make_surebet(db_session, env, odds=None, age_seconds=5, max_quote_age_seconds=30):
    odds = odds or HAPPY_ODDS
    legs = []
    for operator_slug, selection in zip(("a", "b", "c"), SELECTIONS):
        fetched_at = NOW - timedelta(seconds=age_seconds)
        legs.append(
            {
                "operator_id": str(env["operators"][operator_slug].id),
                "selection": selection,
                "odds": odds[selection],
                "fetched_at": fetched_at.isoformat(),
            }
        )
    surebet = Surebet(
        event_id=env["event"].id,
        sport_slug="football",
        market_slug="1x2",
        match_phase=MatchPhase.PREMATCH,
        legs=legs,
        implied_probability_sum=Decimal("0.90"),
        roi_percent=Decimal("10"),
        status=SurebetStatus.DETECTED,
        detected_at=NOW,
        max_quote_age_seconds=max_quote_age_seconds,
    )
    db_session.add(surebet)
    db_session.commit()
    db_session.refresh(surebet)
    return surebet


def _advance_to_authorized(db_session, env, surebet, connector=None, capital=Decimal("1000000.00")):
    execution = execution_manager.select_surebet(db_session, env["user"].id, surebet, capital)
    execution_manager.validate_execution(db_session, execution, now=NOW)
    execution_manager.prepare_execution(db_session, execution)
    execution_manager.authorize_execution(db_session, execution, env["user"].id)
    db_session.commit()
    db_session.refresh(execution)
    return execution


# --- happy path --------------------------------------------------------


def test_full_lifecycle_completes_and_commits_capital(db_session, env):
    surebet = _make_surebet(db_session, env)
    simulator = SimulatedExecutionConnector(default_scenario=ScenarioOutcome.ACCEPT)
    execution = _advance_to_authorized(db_session, env, surebet)

    bankroll = bankroll_service.get_or_create_bankroll(db_session, env["user"].id)
    assert bankroll.available_capital == Decimal("0.00")
    assert bankroll.reserved_capital == Decimal("1000000.00")

    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: simulator
    )
    db_session.commit()
    db_session.refresh(execution)

    assert execution.status == ExecutionStatus.COMPLETED
    assert execution.closed_at is not None
    assert all(leg.status == ExecutionLegStatus.ACCEPTED for leg in execution.legs)
    assert all(leg.operator_bet_id for leg in execution.legs)

    db_session.refresh(bankroll)
    assert bankroll.reserved_capital == Decimal("0.00")
    assert bankroll.committed_capital == Decimal("1000000.00")
    # Profit is never counted before settlement (section 10).
    assert bankroll.realized_profit == Decimal("0.00")


# --- validate_execution: cambios de cuotas / cuotas antiguas ------------


def test_validate_detects_odds_changed_and_blocks(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = execution_manager.select_surebet(
        db_session, env["user"].id, surebet, Decimal("1000000.00")
    )
    db_session.commit()

    # Simulate the odds moving against us between detection and validation
    # by overwriting the snapshot directly (as a fresher Quote row would).
    surebet.legs = [
        {**leg, "odds": "1.50"} if leg["selection"] == "1" else leg for leg in surebet.legs
    ]
    db_session.add(surebet)
    db_session.commit()

    with pytest.raises(SurebetValidationError) as exc:
        execution_manager.validate_execution(db_session, execution, now=NOW)
    assert exc.value.reason == "no_arbitrage"

    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.FAILED
    assert "no_arbitrage" in execution.last_error


def test_validate_rejects_stale_quotes(db_session, env):
    surebet = _make_surebet(db_session, env, age_seconds=120, max_quote_age_seconds=30)
    execution = execution_manager.select_surebet(
        db_session, env["user"].id, surebet, Decimal("1000000.00")
    )
    db_session.commit()

    with pytest.raises(SurebetValidationError) as exc:
        execution_manager.validate_execution(db_session, execution, now=NOW)
    assert exc.value.reason == "stale_quote"

    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.FAILED


# --- autorizacion obligatoria --------------------------------------------


def test_submit_requires_prior_authorization(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = execution_manager.select_surebet(
        db_session, env["user"].id, surebet, Decimal("1000000.00")
    )
    execution_manager.validate_execution(db_session, execution, now=NOW)
    execution_manager.prepare_execution(db_session, execution)
    db_session.commit()

    simulator = SimulatedExecutionConnector()
    with pytest.raises(ExecutionStateError):
        execution_manager.submit_execution(
            db_session, execution, connector_resolver=lambda slug: simulator
        )


# --- solicitudes duplicadas ------------------------------------------------


def test_submit_never_places_a_resolved_leg_twice(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)
    counting = CountingConnector(SimulatedExecutionConnector(default_scenario=ScenarioOutcome.ACCEPT))

    execution_manager.submit_execution(db_session, execution, connector_resolver=lambda slug: counting)
    db_session.commit()
    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.COMPLETED

    # Calling submit again (e.g. a retried request) must not re-place any leg.
    execution_manager.submit_execution(db_session, execution, connector_resolver=lambda slug: counting)
    db_session.commit()

    assert all(count == 1 for count in counting.place_bet_calls.values())
    assert len(counting.place_bet_calls) == 3


# --- rechazo de apuestas / operaciones parciales / exposicion -------------


def test_partial_rejection_computes_exposure_and_can_be_closed(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)

    rejected_key = execution_manager._leg_idempotency_key(execution.id, str(env["operators"]["b"].id), "X")
    simulator = SimulatedExecutionConnector(
        scenarios={rejected_key: ScenarioOutcome.REJECT}, default_scenario=ScenarioOutcome.ACCEPT
    )

    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: simulator
    )
    db_session.commit()
    db_session.refresh(execution)

    assert execution.status == ExecutionStatus.PARTIAL

    exposure = execution_manager.compute_exposure(execution)
    assert exposure.uncovered_selections == ["X"]
    assert sorted(exposure.accepted_selections) == ["1", "2"]
    assert exposure.committed_capital == exposure.at_risk_amount
    assert exposure.committed_capital > 0

    bankroll = bankroll_service.get_or_create_bankroll(db_session, env["user"].id)
    # The rejected leg's stake must have been released back to available,
    # not left stuck as reserved or wrongly counted as committed.
    assert bankroll.available_capital > Decimal("0.00")

    closed = execution_manager.close_with_exposure(db_session, execution)
    db_session.commit()
    assert closed.status == ExecutionStatus.CLOSED_WITH_EXPOSURE
    assert closed.closed_at is not None


def test_coverage_alternatives_suggests_untapped_operator_quote(db_session, env):
    from app.models.quote import Quote

    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)

    # A 4th operator (not used in this execution) offering the uncovered
    # selection "X" is a coverage candidate.
    extra_operator = Operator(slug="d", name="D", connector_type=ConnectorType.SIMULATED)
    db_session.add(extra_operator)
    db_session.flush()
    db_session.add(
        Quote(
            event_id=env["event"].id,
            operator_id=extra_operator.id,
            market_slug="1x2",
            selection="X",
            odds=Decimal("3.70"),
            fetched_at=NOW - timedelta(seconds=5),
        )
    )
    db_session.commit()

    rejected_key = execution_manager._leg_idempotency_key(execution.id, str(env["operators"]["b"].id), "X")
    simulator = SimulatedExecutionConnector(
        scenarios={rejected_key: ScenarioOutcome.REJECT}, default_scenario=ScenarioOutcome.ACCEPT
    )
    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: simulator
    )
    db_session.commit()
    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.PARTIAL

    alternatives = execution_manager.find_coverage_alternatives(db_session, execution, now=NOW)
    assert len(alternatives) == 1
    assert alternatives[0].operator_slug == "d"
    assert alternatives[0].selection == "X"


# --- fallos de conexion / recuperacion de estados desconocidos -----------


def test_connection_failure_marks_leg_unknown_without_retry(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)

    failing_key = execution_manager._leg_idempotency_key(execution.id, str(env["operators"]["a"].id), "1")
    simulator = SimulatedExecutionConnector(
        scenarios={failing_key: ScenarioOutcome.CONNECTION_ERROR},
        default_scenario=ScenarioOutcome.ACCEPT,
    )
    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: simulator
    )
    db_session.commit()
    db_session.refresh(execution)

    # One leg unresolved -> execution stays in-flight, not prematurely
    # classified as completed, failed, or partial.
    assert execution.status == ExecutionStatus.SUBMITTING
    failing_leg = next(leg for leg in execution.legs if leg.selection == "1")
    assert failing_leg.status == ExecutionLegStatus.UNKNOWN
    assert "connection_error" in failing_leg.error_message


def test_reconcile_resolves_pending_leg_without_resubmitting(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)

    pending_key = execution_manager._leg_idempotency_key(execution.id, str(env["operators"]["a"].id), "1")
    simulator = SimulatedExecutionConnector(
        scenarios={pending_key: ScenarioOutcome.PENDING}, default_scenario=ScenarioOutcome.ACCEPT
    )
    counting = CountingConnector(simulator)

    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: counting
    )
    db_session.commit()
    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.SUBMITTING
    assert counting.place_bet_calls[pending_key] == 1

    # The operator confirms the bet some time later.
    simulator.resolve_pending(pending_key, ScenarioOutcome.ACCEPT, accepted_odds=Decimal("2.50"))

    execution = execution_manager.reconcile_execution(
        db_session, execution, connector_resolver=lambda slug: counting
    )
    db_session.commit()
    db_session.refresh(execution)

    assert execution.status == ExecutionStatus.COMPLETED
    # reconcile must check status, never place a second bet.
    assert counting.place_bet_calls[pending_key] == 1


# --- cancelacion y liquidacion --------------------------------------------


def test_cancel_before_submission_releases_reservation(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)

    bankroll = bankroll_service.get_or_create_bankroll(db_session, env["user"].id)
    assert bankroll.reserved_capital == Decimal("1000000.00")

    execution_manager.cancel_execution(db_session, execution)
    db_session.commit()
    db_session.refresh(execution)
    db_session.refresh(bankroll)

    assert execution.status == ExecutionStatus.CANCELLED
    assert bankroll.reserved_capital == Decimal("0.00")
    assert bankroll.available_capital == Decimal("1000000.00")


def test_settle_leg_only_then_counts_as_profit(db_session, env):
    surebet = _make_surebet(db_session, env)
    execution = _advance_to_authorized(db_session, env, surebet)
    simulator = SimulatedExecutionConnector(default_scenario=ScenarioOutcome.ACCEPT)
    execution = execution_manager.submit_execution(
        db_session, execution, connector_resolver=lambda slug: simulator
    )
    db_session.commit()
    db_session.refresh(execution)
    assert execution.status == ExecutionStatus.COMPLETED

    winning_leg = next(leg for leg in execution.legs if leg.selection == "1")
    losing_legs = [leg for leg in execution.legs if leg.selection != "1"]

    execution_manager.settle_leg(db_session, execution, winning_leg, won=True)
    for leg in losing_legs:
        execution_manager.settle_leg(db_session, execution, leg, won=False)
    db_session.commit()

    bankroll = bankroll_service.get_or_create_bankroll(db_session, env["user"].id)
    assert bankroll.committed_capital == Decimal("0.00")
    assert bankroll.realized_profit > Decimal("0.00")
    assert all(leg.status == ExecutionLegStatus.SETTLED for leg in [winning_leg, *losing_legs])
