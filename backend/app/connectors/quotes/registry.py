"""Resolves which quote-collector connector to use for an operator.

Real per-operator connectors (official API / authorized feed / permitted
public source / authorized browser automation) register themselves here
once their integration is verified. A real connector is only used when
BOTH a class is registered for the operator's slug below AND the
operator's own `connector_verified` flag is set (section 17 Fase 7) —
a connector_type of e.g. official_api on the Operator row records intent
for when a real integration lands, it does not make one exist.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.connectors.quotes.base import OperatorQuoteConnector
from app.connectors.quotes.simulator import SimulatedQuoteConnector

if TYPE_CHECKING:
    from app.models.operator import Operator

# Real connectors register themselves here as they're verified, e.g.:
#   REAL_CONNECTORS["betplay"] = BetPlayQuoteConnector
REAL_CONNECTORS: dict[str, type[OperatorQuoteConnector]] = {}


def get_quote_connector(operator: "Operator") -> OperatorQuoteConnector:
    if operator.connector_verified and operator.slug in REAL_CONNECTORS:
        return REAL_CONNECTORS[operator.slug]()
    return SimulatedQuoteConnector(operator.slug)
