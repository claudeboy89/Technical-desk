"""Resolves which execution connector to use for an operator.

Real per-operator connectors are added in Fase 7, gated behind
settings.real_execution_enabled. Until that switch is explicitly turned
on and a real connector exists for the operator, every operator uses the
shared simulator — no real money ever moves from this code path
(section 17 Fase 7, section 15).
"""

from __future__ import annotations

from app.connectors.execution.base import OperatorExecutionConnector
from app.connectors.execution.simulator import SimulatedExecutionConnector
from app.core.config import get_settings

# Real connectors register themselves here in Fase 7, e.g.:
#   REAL_CONNECTORS["betplay"] = BetPlayExecutionConnector
REAL_CONNECTORS: dict[str, type[OperatorExecutionConnector]] = {}

_shared_simulator = SimulatedExecutionConnector()


def get_connector_for_operator(operator_slug: str) -> OperatorExecutionConnector:
    settings = get_settings()
    if settings.real_execution_enabled and operator_slug in REAL_CONNECTORS:
        return REAL_CONNECTORS[operator_slug]()
    return _shared_simulator


def get_simulator() -> SimulatedExecutionConnector:
    """Direct access to the shared simulator instance, e.g. for tests or
    demo scripts that need to script scenarios/resolve pending bets.
    """
    return _shared_simulator
