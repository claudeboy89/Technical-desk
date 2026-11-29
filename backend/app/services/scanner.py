"""Top-level scanning orchestrator (section 4): decides, per tick, which
agents are due to run given their own configured interval, schedule and
pause state, collects quotes for each independently, then runs arbitrage
detection over whatever (event, market) pairs were actually touched this
tick.

This module is plain, synchronous, DB-session-based Python — it has no
Celery import and no knowledge of how often it is invoked. app.workers
calls it on a timer; tests call it directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.enums import AgentStatus
from app.services.quote_collector import CollectionResult, collect_for_agent
from app.services.runtime_config import get_runtime_config
from app.services.surebet_detector import DetectionResult, expire_stale_surebets, run_detection_tick

DEFAULT_MAX_QUOTE_AGE_SECONDS = 30


@dataclass(frozen=True)
class EffectiveInterval:
    seconds: int
    clamped: bool
    operator_minimum_seconds: int


def effective_poll_interval_seconds(agent: Agent) -> EffectiveInterval:
    """The operator's own rate limit always wins over a faster
    user-configured interval (section 4: "El sistema debe respetar los
    limites de cada proveedor... debe informar la frecuencia maxima
    compatible").
    """
    configured = agent.configuration.poll_interval_seconds if agent.configuration else 60
    minimum = agent.operator.max_poll_frequency_seconds
    if configured < minimum:
        return EffectiveInterval(seconds=minimum, clamped=True, operator_minimum_seconds=minimum)
    return EffectiveInterval(seconds=configured, clamped=False, operator_minimum_seconds=minimum)


def _parse_hhmm(value: str) -> tuple[int, int]:
    hour, minute = value.split(":")
    return int(hour), int(minute)


def is_within_schedule(agent: Agent, now: datetime) -> bool:
    configuration = agent.configuration
    if configuration is None:
        return True

    if configuration.active_days and now.weekday() not in configuration.active_days:
        return False

    if configuration.active_from and configuration.active_to:
        start_h, start_m = _parse_hhmm(configuration.active_from)
        end_h, end_m = _parse_hhmm(configuration.active_to)
        start_minutes = start_h * 60 + start_m
        end_minutes = end_h * 60 + end_m
        now_minutes = now.hour * 60 + now.minute
        if start_minutes <= end_minutes:
            if not (start_minutes <= now_minutes <= end_minutes):
                return False
        # An overnight window (start > end, e.g. 22:00-06:00) always
        # contains some part of every day, so no further check is needed.
    return True


def should_run_now(agent: Agent, now: datetime) -> bool:
    if agent.status != AgentStatus.RUNNING:
        return False
    if not is_within_schedule(agent, now):
        return False
    if agent.last_run_at is None:
        return True
    interval = effective_poll_interval_seconds(agent)
    elapsed = (now - agent.last_run_at).total_seconds()
    return elapsed >= interval.seconds


@dataclass(frozen=True)
class TickResult:
    scanner_enabled: bool
    agents_considered: int = 0
    agents_run: int = 0
    collection_results: list[CollectionResult] = field(default_factory=list)
    detection: DetectionResult | None = None
    surebets_expired: int = 0


def run_scanner_tick(db: Session, now: datetime | None = None) -> TickResult:
    now = now or datetime.now(timezone.utc)
    config = get_runtime_config(db)

    if not config.scanner_enabled:
        return TickResult(scanner_enabled=False)

    agents = db.query(Agent).all()
    collection_results: list[CollectionResult] = []
    touched: set[tuple] = set()

    for agent in agents:
        if not should_run_now(agent, now):
            continue
        result = collect_for_agent(db, agent, now)
        collection_results.append(result)
        touched.update(result.touched_event_markets)

    detection = run_detection_tick(
        db,
        touched_event_markets=list(touched),
        min_roi_percent=Decimal(str(config.min_roi_percent)),
        max_quote_age_seconds=DEFAULT_MAX_QUOTE_AGE_SECONDS,
        now=now,
    )

    stale_after = max(config.prematch_scan_interval_seconds, config.live_scan_interval_seconds) * 4
    expired = expire_stale_surebets(db, now, stale_after)

    db.commit()

    return TickResult(
        scanner_enabled=True,
        agents_considered=len(agents),
        agents_run=len(collection_results),
        collection_results=collection_results,
        detection=detection,
        surebets_expired=expired,
    )
