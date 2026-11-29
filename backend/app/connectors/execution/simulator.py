"""In-memory simulated operator connector — the only connector allowed to
run while REAL_EXECUTION_ENABLED is false (section 15/17 Fase 7: "Incluir
un simulador que permita probar todos los estados sin utilizar dinero
real").

It never moves real money and never talks to the network. Callers choose
how each simulated bet resolves via `scenarios` (keyed by
idempotency_key), so tests can exercise every leg outcome (accepted,
rejected, pending-then-resolved, unknown, connection failure)
deterministically.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from enum import Enum

from app.connectors.execution.base import (
    BetStatusResult,
    ConnectorOutcome,
    OperatorExecutionConnector,
    PlaceBetRequest,
    PlaceBetResult,
)


class ScenarioOutcome(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    PENDING = "pending"
    UNKNOWN = "unknown"
    CONNECTION_ERROR = "connection_error"


class SimulatedExecutionConnector(OperatorExecutionConnector):
    def __init__(
        self,
        scenarios: dict[str, ScenarioOutcome] | None = None,
        default_scenario: ScenarioOutcome = ScenarioOutcome.ACCEPT,
    ):
        self._scenarios = dict(scenarios or {})
        self._default_scenario = default_scenario
        self._results: dict[str, PlaceBetResult] = {}

    def set_scenario(self, idempotency_key: str, scenario: ScenarioOutcome) -> None:
        self._scenarios[idempotency_key] = scenario

    def resolve_pending(
        self, idempotency_key: str, scenario: ScenarioOutcome, accepted_odds: Decimal | None = None
    ) -> None:
        """Test/demo helper simulating the operator confirming a PENDING
        bet some time after submission. reconcile() will pick this up.
        """
        if idempotency_key not in self._results:
            raise KeyError(f"no simulated bet placed for {idempotency_key}")
        request_stake = self._results[idempotency_key].accepted_stake
        self._results[idempotency_key] = self._build_result(
            scenario, idempotency_key, accepted_odds, request_stake
        )

    def place_bet(self, request: PlaceBetRequest) -> PlaceBetResult:
        if request.idempotency_key in self._results:
            # Operator-side idempotency: a retried request with the same
            # key must never place a second bet (section 9).
            return self._results[request.idempotency_key]

        scenario = self._scenarios.get(request.idempotency_key, self._default_scenario)
        if scenario == ScenarioOutcome.CONNECTION_ERROR:
            raise ConnectionError(f"simulated connection failure placing {request.idempotency_key}")

        result = self._build_result(scenario, request.idempotency_key, request.odds, request.stake)
        self._results[request.idempotency_key] = result
        return result

    def check_bet_status(self, idempotency_key: str) -> BetStatusResult:
        result = self._results.get(idempotency_key)
        if result is None:
            return BetStatusResult(
                outcome=ConnectorOutcome.UNKNOWN, error_message="no record of this bet"
            )
        return BetStatusResult(
            outcome=result.outcome,
            operator_bet_id=result.operator_bet_id,
            accepted_odds=result.accepted_odds,
            accepted_stake=result.accepted_stake,
            error_message=result.error_message,
        )

    @staticmethod
    def _build_result(
        scenario: ScenarioOutcome,
        idempotency_key: str,
        odds: Decimal | None,
        stake: Decimal | None,
    ) -> PlaceBetResult:
        if scenario == ScenarioOutcome.ACCEPT:
            return PlaceBetResult(
                outcome=ConnectorOutcome.ACCEPTED,
                operator_bet_id=f"sim-{uuid.uuid4().hex[:12]}",
                accepted_odds=odds,
                accepted_stake=stake,
            )
        if scenario == ScenarioOutcome.REJECT:
            return PlaceBetResult(
                outcome=ConnectorOutcome.REJECTED, error_message="simulated rejection"
            )
        if scenario == ScenarioOutcome.PENDING:
            return PlaceBetResult(
                outcome=ConnectorOutcome.PENDING,
                operator_bet_id=f"sim-{uuid.uuid4().hex[:12]}",
                accepted_stake=stake,
            )
        if scenario == ScenarioOutcome.UNKNOWN:
            return PlaceBetResult(
                outcome=ConnectorOutcome.UNKNOWN, error_message="simulated ambiguous response"
            )
        raise ValueError(f"unhandled scenario {scenario}")
