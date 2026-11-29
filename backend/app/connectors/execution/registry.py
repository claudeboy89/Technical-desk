"""Resolves which execution connector to use for an operator.

A real connector is only ever used when *three* independent conditions
all hold: settings.real_execution_enabled is true (the global kill
switch), the operator's own `connector_verified` flag is set (a human
sign-off that permissions/security/correctness were actually checked —
section 17 Fase 7), and a real connector class is registered for its
slug below. Missing any one of the three falls back to the simulator —
no real money ever moves from this code path until all three are true
(section 15).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.connectors.execution.base import OperatorExecutionConnector
from app.connectors.execution.simulator import SimulatedExecutionConnector
from app.core.config import get_settings

if TYPE_CHECKING:
    from app.models.operator import Operator

# Real connectors register themselves here once implemented, e.g.:
#   REAL_CONNECTORS["betplay"] = BetPlayExecutionConnector
# Registering a class here is a *technical* gate only — it does nothing
# on its own. The operator row's connector_verified flag is the separate
# business/security sign-off; both are required (see module docstring).
REAL_CONNECTORS: dict[str, type[OperatorExecutionConnector]] = {}

_shared_simulator = SimulatedExecutionConnector()


def get_connector_for_operator(operator: "Operator") -> OperatorExecutionConnector:
    settings = get_settings()
    if (
        settings.real_execution_enabled
        and operator.connector_verified
        and operator.slug in REAL_CONNECTORS
    ):
        return REAL_CONNECTORS[operator.slug]()
    return _shared_simulator


def get_simulator() -> SimulatedExecutionConnector:
    """Direct access to the shared simulator instance, e.g. for tests or
    demo scripts that need to script scenarios/resolve pending bets.
    """
    return _shared_simulator
