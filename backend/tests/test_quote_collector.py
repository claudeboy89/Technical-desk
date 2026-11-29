from datetime import datetime, timezone

import pytest

from app.connectors.quotes.simulator import SimulatedQuoteConnector
from app.models.agent import Agent, AgentConfiguration
from app.models.enums import AgentStatus, ConnectorType
from app.models.event import Event
from app.models.operator import Operator
from app.models.quote import Quote
from app.services.quote_collector import CONSECUTIVE_ERRORS_BEFORE_AUTO_PAUSE, collect_for_agent

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _make_agent(db_session, slug="collector-test", sport_slugs=None, market_slugs=None):
    operator = Operator(slug=slug, name=slug, connector_type=ConnectorType.SIMULATED)
    db_session.add(operator)
    db_session.flush()
    agent = Agent(operator_id=operator.id, status=AgentStatus.RUNNING)
    db_session.add(agent)
    db_session.flush()
    config = AgentConfiguration(
        agent_id=agent.id,
        sport_slugs=sport_slugs or [],
        market_slugs=market_slugs or [],
    )
    db_session.add(config)
    db_session.commit()
    db_session.refresh(agent)
    return agent


# --- simulator determinism -------------------------------------------------


def test_simulated_connector_is_deterministic_for_same_instant():
    connector = SimulatedQuoteConnector("determinism-test")
    first = connector.fetch_quotes([], [], NOW)
    second = connector.fetch_quotes([], [], NOW)
    assert [(s.selection, s.odds) for s in first] == [(s.selection, s.odds) for s in second]


def test_simulated_connector_differs_across_operators():
    a = SimulatedQuoteConnector("operator-a").fetch_quotes([], [], NOW)
    b = SimulatedQuoteConnector("operator-b").fetch_quotes([], [], NOW)
    odds_a = {(s.event_external_ref, s.selection): s.odds for s in a}
    odds_b = {(s.event_external_ref, s.selection): s.odds for s in b}
    assert odds_a != odds_b


def test_simulated_connector_respects_sport_and_market_filters():
    connector = SimulatedQuoteConnector("filter-test")
    assert connector.fetch_quotes(["basketball"], [], NOW) == []
    assert connector.fetch_quotes([], ["handicap"], NOW) == []
    assert len(connector.fetch_quotes(["football"], ["1x2"], NOW)) > 0


# --- collect_for_agent -------------------------------------------------


def test_collect_for_agent_persists_events_and_quotes(db_session):
    agent = _make_agent(db_session)
    result = collect_for_agent(db_session, agent, NOW)
    db_session.commit()

    assert result.success is True
    assert result.quotes_collected > 0
    assert db_session.query(Event).count() >= 1
    assert db_session.query(Quote).filter(Quote.operator_id == agent.operator_id).count() == (
        result.quotes_collected
    )

    db_session.refresh(agent)
    assert agent.last_run_at == NOW
    assert agent.last_success_at == NOW
    assert agent.consecutive_errors == 0
    assert agent.last_error is None


def test_collect_for_agent_scoped_to_unmatched_sport_collects_nothing(db_session):
    agent = _make_agent(db_session, sport_slugs=["basketball"])
    result = collect_for_agent(db_session, agent, NOW)
    assert result.success is True
    assert result.quotes_collected == 0


def test_collect_for_agent_records_failure_without_raising(db_session, monkeypatch):
    agent = _make_agent(db_session)

    class FailingConnector:
        def fetch_quotes(self, *args, **kwargs):
            raise ConnectionError("simulated upstream failure")

    monkeypatch.setattr(
        "app.services.quote_collector.get_quote_connector", lambda slug: FailingConnector()
    )

    result = collect_for_agent(db_session, agent, NOW)
    db_session.commit()

    assert result.success is False
    assert "simulated upstream failure" in result.error

    db_session.refresh(agent)
    assert agent.consecutive_errors == 1
    assert "simulated upstream failure" in agent.last_error
    assert agent.status == AgentStatus.RUNNING  # one failure alone must not pause it


def test_collect_for_agent_auto_pauses_after_consecutive_failures(db_session, monkeypatch):
    agent = _make_agent(db_session)

    class FailingConnector:
        def fetch_quotes(self, *args, **kwargs):
            raise ConnectionError("still down")

    monkeypatch.setattr(
        "app.services.quote_collector.get_quote_connector", lambda slug: FailingConnector()
    )

    for _ in range(CONSECUTIVE_ERRORS_BEFORE_AUTO_PAUSE):
        collect_for_agent(db_session, agent, NOW)
    db_session.commit()
    db_session.refresh(agent)

    assert agent.consecutive_errors == CONSECUTIVE_ERRORS_BEFORE_AUTO_PAUSE
    assert agent.status == AgentStatus.ERROR
