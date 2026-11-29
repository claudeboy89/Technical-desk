from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.connectors.quotes.base import QuoteSnapshot
from app.models.agent import Agent, AgentConfiguration
from app.models.enums import AgentStatus, ConnectorType, SurebetStatus
from app.models.market import Market
from app.models.operator import Operator
from app.models.quote import Quote
from app.models.runtime_config import RuntimeConfig
from app.models.surebet import Surebet
from app.services.scanner import (
    effective_poll_interval_seconds,
    is_within_schedule,
    run_scanner_tick,
    should_run_now,
)

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)  # a Thursday


def _agent(db_session, slug, max_poll_frequency_seconds=60, poll_interval_seconds=60, **config_kwargs):
    operator = Operator(
        slug=slug,
        name=slug,
        connector_type=ConnectorType.SIMULATED,
        max_poll_frequency_seconds=max_poll_frequency_seconds,
    )
    db_session.add(operator)
    db_session.flush()
    agent = Agent(operator_id=operator.id, status=AgentStatus.RUNNING)
    db_session.add(agent)
    db_session.flush()
    config = AgentConfiguration(agent_id=agent.id, poll_interval_seconds=poll_interval_seconds, **config_kwargs)
    db_session.add(config)
    db_session.commit()
    db_session.refresh(agent)
    return agent


# --- effective_poll_interval_seconds ----------------------------------------


def test_clamps_to_operator_minimum_when_configured_interval_is_faster(db_session):
    agent = _agent(db_session, "clamp-test", max_poll_frequency_seconds=60, poll_interval_seconds=15)
    result = effective_poll_interval_seconds(agent)
    assert result.seconds == 60
    assert result.clamped is True


def test_uses_configured_interval_when_already_slower_than_minimum(db_session):
    agent = _agent(db_session, "no-clamp-test", max_poll_frequency_seconds=60, poll_interval_seconds=180)
    result = effective_poll_interval_seconds(agent)
    assert result.seconds == 180
    assert result.clamped is False


# --- schedule windows --------------------------------------------------------


def test_is_within_schedule_true_with_no_restrictions(db_session):
    agent = _agent(db_session, "sched-open")
    assert is_within_schedule(agent, NOW) is True


def test_is_within_schedule_false_outside_active_days(db_session):
    agent = _agent(db_session, "sched-days")
    other_weekday = (NOW.weekday() + 1) % 7
    agent.configuration.active_days = [other_weekday]
    db_session.commit()
    assert is_within_schedule(agent, NOW) is False


def test_is_within_schedule_respects_time_window(db_session):
    agent = _agent(db_session, "sched-hours")
    agent.configuration.active_from = "00:00"
    agent.configuration.active_to = "01:00"
    db_session.commit()
    assert is_within_schedule(agent, NOW) is False  # NOW is 12:00


# --- should_run_now ----------------------------------------------------------


def test_should_run_now_true_on_first_run(db_session):
    agent = _agent(db_session, "first-run")
    assert should_run_now(agent, NOW) is True


def test_should_run_now_false_before_interval_elapses(db_session):
    agent = _agent(db_session, "too-soon", poll_interval_seconds=120, max_poll_frequency_seconds=1)
    agent.last_run_at = NOW - timedelta(seconds=30)
    db_session.commit()
    assert should_run_now(agent, NOW) is False


def test_should_run_now_true_after_interval_elapses(db_session):
    agent = _agent(db_session, "due-again", poll_interval_seconds=60, max_poll_frequency_seconds=1)
    agent.last_run_at = NOW - timedelta(seconds=61)
    db_session.commit()
    assert should_run_now(agent, NOW) is True


def test_should_run_now_false_when_paused(db_session):
    agent = _agent(db_session, "paused-agent")
    agent.status = AgentStatus.PAUSED
    db_session.commit()
    assert should_run_now(agent, NOW) is False


# --- run_scanner_tick: fault isolation across agents (section 4) -----------


class _FixedConnector:
    def __init__(self, snapshots):
        self._snapshots = snapshots

    def fetch_quotes(self, sport_slugs, market_slugs, now):
        return self._snapshots


class _FailingConnector:
    def fetch_quotes(self, sport_slugs, market_slugs, now):
        raise ConnectionError("operator is down")


def _snapshot(operator_external_event, selection, odds):
    return QuoteSnapshot(
        event_external_ref=operator_external_event,
        sport_slug="football",
        competition="Scanner Test",
        home_team="Home",
        away_team="Away",
        starts_at=NOW + timedelta(hours=2),
        is_live=False,
        market_slug="1x2",
        selection=selection,
        odds=Decimal(odds),
        fetched_at=NOW,
    )


def _enable_scanner(db_session, min_roi_percent="0"):
    config = db_session.query(RuntimeConfig).first() or RuntimeConfig()
    config.scanner_enabled = True
    config.min_roi_percent = Decimal(min_roi_percent)
    db_session.add(config)
    db_session.commit()


def test_scanner_tick_does_nothing_when_disabled(db_session):
    _agent(db_session, "disabled-scanner-agent")
    result = run_scanner_tick(db_session, now=NOW)
    assert result.scanner_enabled is False
    assert result.agents_run == 0


def test_scanner_tick_collects_due_agents_and_detects_arbitrage(db_session, monkeypatch):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    db_session.commit()
    _enable_scanner(db_session)

    agent_a = _agent(db_session, "tick-a", max_poll_frequency_seconds=1, poll_interval_seconds=1)
    agent_b = _agent(db_session, "tick-b", max_poll_frequency_seconds=1, poll_interval_seconds=1)
    agent_c = _agent(db_session, "tick-c", max_poll_frequency_seconds=1, poll_interval_seconds=1)

    connectors = {
        "tick-a": _FixedConnector([_snapshot("evt-1", "1", "2.50")]),
        "tick-b": _FixedConnector([_snapshot("evt-1", "X", "3.80")]),
        "tick-c": _FixedConnector([_snapshot("evt-1", "2", "4.20")]),
    }
    monkeypatch.setattr(
        "app.services.quote_collector.get_quote_connector", lambda operator: connectors[operator.slug]
    )

    result = run_scanner_tick(db_session, now=NOW)

    assert result.scanner_enabled is True
    assert result.agents_run == 3
    assert result.detection.surebets_active == 1
    assert db_session.query(Quote).count() == 3

    surebet = db_session.query(Surebet).filter(Surebet.status == SurebetStatus.DETECTED).one()
    assert surebet.roi_percent > 0

    for agent in (agent_a, agent_b, agent_c):
        db_session.refresh(agent)
        assert agent.last_success_at == NOW


def test_scanner_tick_isolates_one_agents_failure_from_the_others(db_session, monkeypatch):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    db_session.commit()
    _enable_scanner(db_session)

    agent_a = _agent(db_session, "iso-a", max_poll_frequency_seconds=1, poll_interval_seconds=1)
    agent_b = _agent(db_session, "iso-b", max_poll_frequency_seconds=1, poll_interval_seconds=1)

    connectors = {
        "iso-a": _FailingConnector(),
        "iso-b": _FixedConnector([_snapshot("evt-2", "1", "2.50")]),
    }
    monkeypatch.setattr(
        "app.services.quote_collector.get_quote_connector", lambda operator: connectors[operator.slug]
    )

    result = run_scanner_tick(db_session, now=NOW)

    assert result.agents_run == 2
    by_agent = {r.agent_id: r for r in result.collection_results}
    assert by_agent[agent_a.id].success is False
    assert by_agent[agent_b.id].success is True
    assert by_agent[agent_b.id].quotes_collected == 1

    db_session.refresh(agent_a)
    db_session.refresh(agent_b)
    assert agent_a.consecutive_errors == 1
    assert agent_a.status == AgentStatus.RUNNING  # a single failure must not pause it
    assert agent_b.consecutive_errors == 0
    assert db_session.query(Quote).count() == 1  # iso-b's quote still landed


def test_scanner_tick_skips_paused_agent_but_runs_others(db_session, monkeypatch):
    _enable_scanner(db_session)
    agent_a = _agent(db_session, "pause-a", max_poll_frequency_seconds=1, poll_interval_seconds=1)
    agent_b = _agent(db_session, "pause-b", max_poll_frequency_seconds=1, poll_interval_seconds=1)
    agent_a.status = AgentStatus.PAUSED
    db_session.commit()

    calls = []

    class TrackingConnector:
        def __init__(self, slug):
            self.slug = slug

        def fetch_quotes(self, *args, **kwargs):
            calls.append(self.slug)
            return []

    monkeypatch.setattr(
        "app.services.quote_collector.get_quote_connector", lambda operator: TrackingConnector(operator.slug)
    )

    run_scanner_tick(db_session, now=NOW)
    assert calls == ["pause-b"]
