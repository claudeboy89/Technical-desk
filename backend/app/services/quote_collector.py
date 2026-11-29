"""Per-agent quote collection (section 3/4): each operator's agent is
collected independently through this module, and a failure collecting
for one agent is caught here and recorded on that agent alone — it must
never propagate and stop any other agent's collection from running
(section 4: "Si un operador falla, los demas deben continuar
funcionando").
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from app.connectors.quotes.base import QuoteSnapshot
from app.connectors.quotes.registry import get_quote_connector
from app.models.agent import Agent
from app.models.enums import AgentStatus
from app.models.event import Event
from app.models.quote import Quote

# After this many consecutive failures, an agent is taken out of
# RUNNING automatically (section 3: "Configuracion de limites y
# errores") — it stays out until a user reactivates it via
# PATCH /agents/{id}/status, which also clears the error count.
CONSECUTIVE_ERRORS_BEFORE_AUTO_PAUSE = 5


@dataclass(frozen=True)
class CollectionResult:
    agent_id: uuid.UUID
    success: bool
    quotes_collected: int = 0
    touched_event_markets: list[tuple[uuid.UUID, str]] = field(default_factory=list)
    error: str | None = None


def get_or_create_event(db: Session, snapshot: QuoteSnapshot) -> Event:
    """Matches a connector's reported event to one canonical Event row.

    Real operators identify "the same" match differently, so a genuine
    integration needs a dedicated matching/normalization step; the
    simulator sidesteps this by every operator reporting the same
    (sport, competition, home, away) tuple for a given demo fixture, so
    matching on that tuple is enough here (see connectors/quotes/base.py
    QuoteSnapshot docstring).
    """
    event = (
        db.query(Event)
        .filter(
            Event.sport_slug == snapshot.sport_slug,
            Event.competition == snapshot.competition,
            Event.home_team == snapshot.home_team,
            Event.away_team == snapshot.away_team,
        )
        .first()
    )
    if event is None:
        event = Event(
            sport_slug=snapshot.sport_slug,
            competition=snapshot.competition,
            home_team=snapshot.home_team,
            away_team=snapshot.away_team,
            starts_at=snapshot.starts_at,
        )
        db.add(event)
        db.flush()

    event.is_live = snapshot.is_live
    if snapshot.is_live:
        event.live_minute = snapshot.live_minute
        event.live_score_home = snapshot.live_score_home
        event.live_score_away = snapshot.live_score_away
        event.live_updated_at = snapshot.fetched_at
    db.add(event)
    return event


def store_quote(db: Session, event: Event, operator_id: uuid.UUID, snapshot: QuoteSnapshot) -> Quote:
    quote = Quote(
        event_id=event.id,
        operator_id=operator_id,
        market_slug=snapshot.market_slug,
        selection=snapshot.selection,
        odds=snapshot.odds,
        fetched_at=snapshot.fetched_at,
        is_live=snapshot.is_live,
    )
    db.add(quote)
    return quote


def collect_for_agent(db: Session, agent: Agent, now: datetime) -> CollectionResult:
    operator = agent.operator
    configuration = agent.configuration

    try:
        connector = get_quote_connector(operator.slug)
        snapshots = connector.fetch_quotes(
            sport_slugs=configuration.sport_slugs if configuration else [],
            market_slugs=configuration.market_slugs if configuration else [],
            now=now,
        )

        touched: set[tuple[uuid.UUID, str]] = set()
        for snapshot in snapshots:
            event = get_or_create_event(db, snapshot)
            store_quote(db, event, operator.id, snapshot)
            touched.add((event.id, snapshot.market_slug))
        db.flush()

        agent.last_run_at = now
        agent.last_success_at = now
        agent.consecutive_errors = 0
        agent.last_error = None
        db.add(agent)
        db.flush()

        return CollectionResult(
            agent_id=agent.id,
            success=True,
            quotes_collected=len(snapshots),
            touched_event_markets=list(touched),
        )
    except Exception as exc:  # noqa: BLE001 - isolate this agent's failure from every other agent
        agent.last_run_at = now
        agent.consecutive_errors += 1
        agent.last_error = str(exc)
        if (
            agent.consecutive_errors >= CONSECUTIVE_ERRORS_BEFORE_AUTO_PAUSE
            and agent.status == AgentStatus.RUNNING
        ):
            agent.status = AgentStatus.ERROR
        db.add(agent)
        db.flush()
        return CollectionResult(agent_id=agent.id, success=False, error=str(exc))
