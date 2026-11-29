"""Resolves which quote-collector connector to use for an operator.

Real per-operator connectors (official API / authorized feed / permitted
public source / authorized browser automation) register themselves here
once their integration is verified. Until then every operator falls back
to the simulator, regardless of its configured `connector_type` — a
connector_type of e.g. official_api on the Operator row records intent
for when a real integration lands, it does not make one exist.
"""

from __future__ import annotations

from app.connectors.quotes.base import OperatorQuoteConnector
from app.connectors.quotes.simulator import SimulatedQuoteConnector

# Real connectors register themselves here as they're verified, e.g.:
#   REAL_CONNECTORS["betplay"] = BetPlayQuoteConnector
REAL_CONNECTORS: dict[str, type[OperatorQuoteConnector]] = {}


def get_quote_connector(operator_slug: str) -> OperatorQuoteConnector:
    if operator_slug in REAL_CONNECTORS:
        return REAL_CONNECTORS[operator_slug]()
    return SimulatedQuoteConnector(operator_slug)
