"""The safety gate this phase adds (section 17 Fase 7): a real connector
is only ever used when ALL of (a) the global real_execution_enabled
switch, (b) the operator's own connector_verified sign-off, and (c) a
real connector class registered for its slug are true at once. These
tests prove each one independently blocks the real connector and falls
back to the simulator.
"""

from datetime import datetime, timezone

import pytest

from app.connectors.execution.base import (
    BetStatusResult,
    ConnectorOutcome,
    OperatorExecutionConnector,
    PlaceBetResult,
)
from app.connectors.execution.registry import REAL_CONNECTORS as REAL_EXECUTION_CONNECTORS
from app.connectors.execution.registry import get_connector_for_operator
from app.connectors.execution.simulator import SimulatedExecutionConnector
from app.connectors.quotes.base import OperatorQuoteConnector
from app.connectors.quotes.registry import REAL_CONNECTORS as REAL_QUOTE_CONNECTORS
from app.connectors.quotes.registry import get_quote_connector
from app.connectors.quotes.simulator import SimulatedQuoteConnector
from app.models.enums import ConnectorType
from app.models.operator import Operator

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


class _FakeRealExecutionConnector(OperatorExecutionConnector):
    def place_bet(self, request):
        return PlaceBetResult(outcome=ConnectorOutcome.ACCEPTED, operator_bet_id="real-1")

    def check_bet_status(self, idempotency_key):
        return BetStatusResult(outcome=ConnectorOutcome.ACCEPTED)


class _FakeRealQuoteConnector(OperatorQuoteConnector):
    def fetch_quotes(self, sport_slugs, market_slugs, now):
        return []


def _operator(verified: bool) -> Operator:
    return Operator(
        slug="gate-test",
        name="Gate Test",
        connector_type=ConnectorType.OFFICIAL_API,
        connector_verified=verified,
    )


# --- execution registry ------------------------------------------------


def test_real_execution_connector_blocked_when_not_verified(monkeypatch):
    monkeypatch.setitem(REAL_EXECUTION_CONNECTORS, "gate-test", _FakeRealExecutionConnector)
    monkeypatch.setattr("app.connectors.execution.registry.get_settings", lambda: _Settings(True))

    connector = get_connector_for_operator(_operator(verified=False))
    assert isinstance(connector, SimulatedExecutionConnector)


def test_real_execution_connector_blocked_when_feature_disabled(monkeypatch):
    monkeypatch.setitem(REAL_EXECUTION_CONNECTORS, "gate-test", _FakeRealExecutionConnector)
    monkeypatch.setattr("app.connectors.execution.registry.get_settings", lambda: _Settings(False))

    connector = get_connector_for_operator(_operator(verified=True))
    assert isinstance(connector, SimulatedExecutionConnector)


def test_real_execution_connector_blocked_when_not_registered(monkeypatch):
    monkeypatch.setattr("app.connectors.execution.registry.get_settings", lambda: _Settings(True))
    connector = get_connector_for_operator(_operator(verified=True))
    assert isinstance(connector, SimulatedExecutionConnector)


def test_real_execution_connector_used_only_when_all_three_conditions_hold(monkeypatch):
    monkeypatch.setitem(REAL_EXECUTION_CONNECTORS, "gate-test", _FakeRealExecutionConnector)
    monkeypatch.setattr("app.connectors.execution.registry.get_settings", lambda: _Settings(True))

    connector = get_connector_for_operator(_operator(verified=True))
    assert isinstance(connector, _FakeRealExecutionConnector)


class _Settings:
    def __init__(self, real_execution_enabled: bool):
        self.real_execution_enabled = real_execution_enabled


# --- quotes registry -----------------------------------------------------


def test_real_quote_connector_blocked_when_not_verified(monkeypatch):
    monkeypatch.setitem(REAL_QUOTE_CONNECTORS, "gate-test", _FakeRealQuoteConnector)
    connector = get_quote_connector(_operator(verified=False))
    assert isinstance(connector, SimulatedQuoteConnector)


def test_real_quote_connector_blocked_when_not_registered():
    connector = get_quote_connector(_operator(verified=True))
    assert isinstance(connector, SimulatedQuoteConnector)


def test_real_quote_connector_used_when_verified_and_registered(monkeypatch):
    monkeypatch.setitem(REAL_QUOTE_CONNECTORS, "gate-test", _FakeRealQuoteConnector)
    connector = get_quote_connector(_operator(verified=True))
    assert isinstance(connector, _FakeRealQuoteConnector)
