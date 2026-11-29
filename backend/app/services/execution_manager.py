"""Orchestrates one Execution through its full lifecycle (section 8):
seleccion -> validacion+calculo -> preparacion -> autorizacion -> envio ->
seguimiento, plus the safeguards section 9 requires for incomplete
operations.

Nothing here ever places a bet without an explicit prior authorize()
call, and nothing here ever submits an *additional* leg automatically to
cover an exposed outcome — that always requires a fresh, explicit
authorization from the user (section 8 Etapa 5, section 9).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.connectors.execution.base import (
    BetStatusResult,
    ConnectorOutcome,
    OperatorExecutionConnector,
    PlaceBetRequest,
    PlaceBetResult,
)
from app.connectors.execution.registry import get_connector_for_operator
from app.models.enums import ExecutionLegStatus, ExecutionStatus, SurebetStatus
from app.models.execution import Execution, ExecutionLeg
from app.models.operator import Operator
from app.models.quote import Quote
from app.models.surebet import Surebet
from app.services import bankroll_service
from app.services.bankroll_service import get_or_create_bankroll
from app.services.surebet_engine import (
    SurebetLegInput,
    SurebetValidationError,
    evaluate_surebet,
)

RESOLVED_LEG_STATUSES = {
    ExecutionLegStatus.ACCEPTED,
    ExecutionLegStatus.REJECTED,
    ExecutionLegStatus.VOIDED,
    ExecutionLegStatus.SETTLED,
}
UNRESOLVED_LEG_STATUSES = {ExecutionLegStatus.PENDING, ExecutionLegStatus.UNKNOWN}

_CONNECTOR_OUTCOME_TO_LEG_STATUS = {
    ConnectorOutcome.ACCEPTED: ExecutionLegStatus.ACCEPTED,
    ConnectorOutcome.REJECTED: ExecutionLegStatus.REJECTED,
    ConnectorOutcome.PENDING: ExecutionLegStatus.PENDING,
    ConnectorOutcome.UNKNOWN: ExecutionLegStatus.UNKNOWN,
}


class ExecutionStateError(Exception):
    def __init__(self, expected: set[ExecutionStatus], actual: ExecutionStatus):
        self.expected = expected
        self.actual = actual
        super().__init__(
            f"execution is {actual.value}, expected one of "
            f"{sorted(s.value for s in expected)}"
        )


def _require_status(execution: Execution, *allowed: ExecutionStatus) -> None:
    if execution.status not in allowed:
        raise ExecutionStateError(set(allowed), execution.status)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- Etapa 1: seleccion -----------------------------------------------------


def select_surebet(
    db: Session, user_id: uuid.UUID, surebet: Surebet, capital: Decimal
) -> Execution:
    if surebet.status != SurebetStatus.DETECTED:
        raise SurebetValidationError(
            "surebet_unavailable", f"surebet is {surebet.status.value}, not detected"
        )
    execution = Execution(
        surebet_id=surebet.id,
        user_id=user_id,
        status=ExecutionStatus.SELECTED,
        requested_capital=capital,
    )
    db.add(execution)
    db.flush()
    return execution


# --- Etapa 2 + 3: validacion y calculo --------------------------------------


def _latest_quote(
    db: Session, event_id: uuid.UUID, operator_id: uuid.UUID, market_slug: str, selection: str
) -> Quote | None:
    return (
        db.query(Quote)
        .filter(
            Quote.event_id == event_id,
            Quote.operator_id == operator_id,
            Quote.market_slug == market_slug,
            Quote.selection == selection,
        )
        .order_by(Quote.fetched_at.desc())
        .first()
    )


def validate_execution(
    db: Session,
    execution: Execution,
    min_roi_percent: Decimal = Decimal("0"),
    now: datetime | None = None,
) -> Execution:
    """Re-queries the freshest known quote for each leg (falling back to
    the surebet's detection-time snapshot if nothing fresher was
    collected) and re-runs the arbitrage math. If the opportunity no
    longer holds, the execution is blocked (FAILED) rather than allowed
    to proceed (section 8 Etapa 2: "Si la oportunidad desaparecio,
    bloquear la operacion.").
    """
    _require_status(execution, ExecutionStatus.SELECTED)
    now = now or _utcnow()
    surebet = execution.surebet

    leg_inputs: list[SurebetLegInput] = []
    operator_by_id: dict[str, uuid.UUID] = {}
    for snapshot_leg in surebet.legs:
        operator_id = uuid.UUID(snapshot_leg["operator_id"])
        operator_by_id[snapshot_leg["operator_id"]] = operator_id
        quote = _latest_quote(db, surebet.event_id, operator_id, surebet.market_slug, snapshot_leg["selection"])
        if quote is not None:
            odds = Decimal(str(quote.odds))
            fetched_at = quote.fetched_at
        else:
            odds = Decimal(str(snapshot_leg["odds"]))
            fetched_at = datetime.fromisoformat(snapshot_leg["fetched_at"])
        leg_inputs.append(
            SurebetLegInput(
                operator_id=snapshot_leg["operator_id"],
                selection=snapshot_leg["selection"],
                odds=odds,
                fetched_at=fetched_at,
            )
        )

    required_selections = [leg["selection"] for leg in surebet.legs]

    try:
        evaluation = evaluate_surebet(
            legs=leg_inputs,
            capital=Decimal(str(execution.requested_capital)),
            required_selections=required_selections,
            now=now,
            max_quote_age_seconds=surebet.max_quote_age_seconds,
            min_roi_percent=min_roi_percent,
        )
    except SurebetValidationError as exc:
        execution.status = ExecutionStatus.FAILED
        execution.last_error = f"{exc.reason}: {exc.detail}"
        db.add(execution)
        db.flush()
        raise

    execution.revalidated_roi_percent = evaluation.roi_net_percent
    execution.expected_profit = evaluation.expected_profit
    execution.last_error = None
    execution.validated_legs = [
        {
            "operator_id": leg.operator_id,
            "selection": leg.selection,
            "odds": str(leg.odds),
            "effective_odds": str(leg.effective_odds),
            "stake": str(leg.stake),
        }
        for leg in evaluation.legs
    ]
    execution.status = ExecutionStatus.VALIDATING
    db.add(execution)
    db.flush()
    return execution


# --- Etapa 4: preparacion ---------------------------------------------------


def _leg_idempotency_key(execution_id: uuid.UUID, operator_id: str, selection: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"execution:{execution_id}:{operator_id}:{selection}"))


def prepare_execution(db: Session, execution: Execution) -> Execution:
    """Materializes the validated plan into ExecutionLeg rows. Idempotent:
    calling it twice for the same execution does not duplicate legs.
    """
    _require_status(execution, ExecutionStatus.VALIDATING)
    if not execution.validated_legs:
        raise ExecutionStateError({ExecutionStatus.VALIDATING}, execution.status)

    existing_by_key = {leg.idempotency_key: leg for leg in execution.legs}

    for planned in execution.validated_legs:
        operator = (
            db.query(Operator).filter(Operator.id == uuid.UUID(planned["operator_id"])).one()
        )
        key = _leg_idempotency_key(execution.id, planned["operator_id"], planned["selection"])
        if key in existing_by_key:
            continue
        db.add(
            ExecutionLeg(
                execution_id=execution.id,
                operator_id=operator.id,
                selection=planned["selection"],
                requested_odds=Decimal(planned["odds"]),
                requested_stake=Decimal(planned["stake"]),
                status=ExecutionLegStatus.PREPARED,
                idempotency_key=key,
            )
        )

    execution.status = ExecutionStatus.PREPARED
    db.add(execution)
    db.flush()
    return execution


# --- Etapa 5: autorizacion ---------------------------------------------------


def authorize_execution(db: Session, execution: Execution, authorized_by_user_id: uuid.UUID) -> Execution:
    _require_status(execution, ExecutionStatus.PREPARED)
    bankroll = get_or_create_bankroll(db, execution.user_id)
    bankroll_service.reserve_capital(
        db, bankroll, Decimal(str(execution.requested_capital)), execution.id
    )
    execution.status = ExecutionStatus.AUTHORIZED
    execution.authorized_at = _utcnow()
    execution.authorized_by_user_id = authorized_by_user_id
    db.add(execution)
    db.flush()
    return execution


# --- Etapa 6: envio ----------------------------------------------------------


def _apply_leg_resolution(
    db: Session, bankroll, execution_id: uuid.UUID, leg: ExecutionLeg
) -> None:
    stake = Decimal(str(leg.requested_stake))
    if leg.status == ExecutionLegStatus.ACCEPTED:
        bankroll_service.commit_reserved_stake(db, bankroll, stake)
    elif leg.status == ExecutionLegStatus.REJECTED:
        bankroll_service.release_reservation(
            db, bankroll, stake, execution_id, note=f"Pata rechazada: {leg.selection}"
        )
    # PENDING/UNKNOWN: capital stays reserved until reconcile() resolves it.


def _resolve_leg_from_connector_outcome(
    leg: ExecutionLeg, result: PlaceBetResult | BetStatusResult, now: datetime
) -> None:
    leg.status = _CONNECTOR_OUTCOME_TO_LEG_STATUS[result.outcome]
    if result.operator_bet_id:
        leg.operator_bet_id = result.operator_bet_id
    if result.accepted_odds is not None:
        leg.accepted_odds = result.accepted_odds
    if result.accepted_stake is not None:
        leg.accepted_stake = result.accepted_stake
    leg.error_message = result.error_message
    if leg.status in RESOLVED_LEG_STATUSES:
        leg.confirmed_at = now


def submit_execution(
    db: Session,
    execution: Execution,
    connector_resolver=get_connector_for_operator,
) -> Execution:
    """Places every not-yet-attempted leg exactly once. Legs already
    SUBMITTED/PENDING/UNKNOWN from a prior call are left untouched here —
    use reconcile() to check on them, never a second place_bet call
    (section 9: never resubmit a request whose result is unknown).
    """
    if execution.status in (
        ExecutionStatus.COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.PARTIAL,
        ExecutionStatus.CLOSED_WITH_EXPOSURE,
        ExecutionStatus.CANCELLED,
    ):
        # Idempotent no-op: a retried submit request after the execution
        # already resolved must never re-attempt any leg (section 9).
        return execution
    _require_status(execution, ExecutionStatus.AUTHORIZED, ExecutionStatus.SUBMITTING)
    execution.status = ExecutionStatus.SUBMITTING
    now = _utcnow()
    bankroll = get_or_create_bankroll(db, execution.user_id)

    for leg in execution.legs:
        if leg.status != ExecutionLegStatus.PREPARED:
            continue

        operator = db.query(Operator).filter(Operator.id == leg.operator_id).one()
        connector: OperatorExecutionConnector = connector_resolver(operator.slug)
        request = PlaceBetRequest(
            idempotency_key=leg.idempotency_key,
            operator_id=operator.slug,
            event_reference=str(execution.surebet.event_id),
            market_slug=execution.surebet.market_slug,
            selection=leg.selection,
            odds=Decimal(str(leg.requested_odds)),
            stake=Decimal(str(leg.requested_stake)),
        )
        leg.submitted_at = now
        try:
            result = connector.place_bet(request)
        except Exception as exc:  # noqa: BLE001 - any connector failure means "unknown", never a retry
            leg.status = ExecutionLegStatus.UNKNOWN
            leg.error_message = f"connection_error: {exc}"
        else:
            _resolve_leg_from_connector_outcome(leg, result, now)

        _apply_leg_resolution(db, bankroll, execution.id, leg)
        db.add(leg)

    execution.status = aggregate_status(execution.legs)
    if execution.status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED):
        execution.closed_at = now
    db.add(execution)
    db.flush()
    return execution


# --- Etapa 7: seguimiento / reconciliacion ----------------------------------


def reconcile_execution(
    db: Session,
    execution: Execution,
    connector_resolver=get_connector_for_operator,
) -> Execution:
    """Checks status (never resubmits) for every leg still PENDING/UNKNOWN,
    and recomputes the overall execution status from the result.
    """
    _require_status(execution, ExecutionStatus.SUBMITTING, ExecutionStatus.PARTIAL)
    now = _utcnow()
    bankroll = get_or_create_bankroll(db, execution.user_id)

    for leg in execution.legs:
        if leg.status not in UNRESOLVED_LEG_STATUSES:
            continue
        operator = db.query(Operator).filter(Operator.id == leg.operator_id).one()
        connector = connector_resolver(operator.slug)
        result = connector.check_bet_status(leg.idempotency_key)
        if result.outcome in UNRESOLVED_LEG_STATUSES:
            continue
        _resolve_leg_from_connector_outcome(leg, result, now)
        _apply_leg_resolution(db, bankroll, execution.id, leg)
        db.add(leg)

    execution.status = aggregate_status(execution.legs)
    if execution.status in (ExecutionStatus.COMPLETED, ExecutionStatus.FAILED):
        execution.closed_at = now
    db.add(execution)
    db.flush()
    return execution


def aggregate_status(legs: list[ExecutionLeg]) -> ExecutionStatus:
    statuses = {leg.status for leg in legs}
    if statuses <= {ExecutionLegStatus.ACCEPTED, ExecutionLegStatus.SETTLED}:
        return ExecutionStatus.COMPLETED
    if statuses <= {ExecutionLegStatus.REJECTED, ExecutionLegStatus.VOIDED}:
        return ExecutionStatus.FAILED
    if statuses & UNRESOLVED_LEG_STATUSES:
        return ExecutionStatus.SUBMITTING
    # No legs left pending/unknown, but a mix of accepted and
    # rejected/voided remains: some capital is committed on an outcome
    # that is no longer hedged on every side (section 9).
    return ExecutionStatus.PARTIAL


# --- section 9: proteccion ante operaciones incompletas ---------------------


@dataclass(frozen=True)
class ExposureReport:
    accepted_selections: list[str]
    uncovered_selections: list[str]
    committed_capital: Decimal
    at_risk_amount: Decimal


def compute_exposure(execution: Execution) -> ExposureReport:
    accepted = [leg for leg in execution.legs if leg.status == ExecutionLegStatus.ACCEPTED]
    uncovered = [leg for leg in execution.legs if leg.status != ExecutionLegStatus.ACCEPTED]
    committed = sum((Decimal(str(leg.accepted_stake or leg.requested_stake)) for leg in accepted), Decimal(0))
    return ExposureReport(
        accepted_selections=[leg.selection for leg in accepted],
        uncovered_selections=[leg.selection for leg in uncovered],
        committed_capital=committed,
        # Worst case: the uncovered outcome happens and none of the
        # accepted bets pay out, so everything staked on them is lost.
        at_risk_amount=committed,
    )


@dataclass(frozen=True)
class CoverageAlternative:
    operator_slug: str
    selection: str
    odds: Decimal
    fetched_at: datetime


def find_coverage_alternatives(
    db: Session, execution: Execution, now: datetime | None = None
) -> list[CoverageAlternative]:
    """Looks up non-stale quotes for the uncovered selections so the user
    can decide whether to authorize an additional bet to close the
    exposure. Never places anything itself (section 9 point 6/7).
    """
    exposure = compute_exposure(execution)
    surebet = execution.surebet
    used_operator_ids = {leg.operator_id for leg in execution.legs}
    now = now or _utcnow()
    alternatives: list[CoverageAlternative] = []

    for selection in exposure.uncovered_selections:
        candidates = (
            db.query(Quote)
            .filter(
                Quote.event_id == surebet.event_id,
                Quote.market_slug == surebet.market_slug,
                Quote.selection == selection,
                Quote.operator_id.notin_(used_operator_ids) if used_operator_ids else True,
            )
            .order_by(Quote.odds.desc())
            .all()
        )
        for quote in candidates:
            age = (now - quote.fetched_at).total_seconds()
            if age > surebet.max_quote_age_seconds:
                continue
            operator = db.query(Operator).filter(Operator.id == quote.operator_id).one()
            alternatives.append(
                CoverageAlternative(
                    operator_slug=operator.slug,
                    selection=selection,
                    odds=Decimal(str(quote.odds)),
                    fetched_at=quote.fetched_at,
                )
            )
    return alternatives


def close_with_exposure(db: Session, execution: Execution) -> Execution:
    _require_status(execution, ExecutionStatus.PARTIAL)
    execution.status = ExecutionStatus.CLOSED_WITH_EXPOSURE
    execution.closed_at = _utcnow()
    db.add(execution)
    db.flush()
    return execution


def settle_leg(db: Session, execution: Execution, leg: ExecutionLeg, won: bool) -> ExecutionLeg:
    """Records a leg's real settlement result once the event has concluded
    (section 10: a bet is never counted as profit until it is settled).
    There is no live settlement feed yet — this is the manual/test entry
    point a future results-feed integration would call automatically.
    """
    if leg.status != ExecutionLegStatus.ACCEPTED:
        raise ExecutionStateError({ExecutionStatus.COMPLETED}, execution.status)
    stake = Decimal(str(leg.accepted_stake or leg.requested_stake))
    odds = Decimal(str(leg.accepted_odds or leg.requested_odds))
    payout = (stake * odds) if won else Decimal(0)

    bankroll = get_or_create_bankroll(db, execution.user_id)
    bankroll_service.settle_stake(db, bankroll, execution.id, stake, payout)

    leg.status = ExecutionLegStatus.SETTLED
    leg.settled_at = _utcnow()
    db.add(leg)
    db.flush()
    return leg


def cancel_execution(db: Session, execution: Execution) -> Execution:
    _require_status(
        execution,
        ExecutionStatus.SELECTED,
        ExecutionStatus.VALIDATING,
        ExecutionStatus.PREPARED,
        ExecutionStatus.AUTHORIZED,
    )
    if execution.status == ExecutionStatus.AUTHORIZED:
        bankroll = get_or_create_bankroll(db, execution.user_id)
        bankroll_service.release_reservation(
            db,
            bankroll,
            Decimal(str(execution.requested_capital)),
            execution.id,
            note="Ejecución cancelada antes del envío",
        )
    execution.status = ExecutionStatus.CANCELLED
    execution.closed_at = _utcnow()
    db.add(execution)
    db.flush()
    return execution
