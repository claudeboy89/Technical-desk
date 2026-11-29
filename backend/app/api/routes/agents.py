import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.agent import Agent
from app.models.enums import AgentStatus
from app.models.user import User
from app.schemas.agent import AgentConfigurationUpdate, AgentRead, AgentStatusUpdate
from app.schemas.scanner import AgentRunResult
from app.services.quote_collector import collect_for_agent
from app.services.runtime_config import get_runtime_config
from app.services.scanner import DEFAULT_MAX_QUOTE_AGE_SECONDS, effective_poll_interval_seconds
from app.services.surebet_detector import run_detection_tick

router = APIRouter(prefix="/agents", tags=["agents"])


def _to_agent_read(agent: Agent) -> AgentRead:
    interval = effective_poll_interval_seconds(agent)
    return AgentRead(
        id=agent.id,
        operator_id=agent.operator_id,
        status=agent.status,
        last_run_at=agent.last_run_at,
        last_success_at=agent.last_success_at,
        last_error=agent.last_error,
        consecutive_errors=agent.consecutive_errors,
        configuration=agent.configuration,
        effective_poll_interval_seconds=interval.seconds,
        poll_interval_clamped=interval.clamped,
    )


@router.get("", response_model=list[AgentRead])
def list_agents(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[AgentRead]:
    return [_to_agent_read(agent) for agent in db.query(Agent).all()]


@router.get("/{agent_id}", response_model=AgentRead)
def get_agent(
    agent_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRead:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return _to_agent_read(agent)


@router.patch("/{agent_id}/status", response_model=AgentRead)
def update_agent_status(
    agent_id: uuid.UUID,
    payload: AgentStatusUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRead:
    """Start/pause/stop a single agent without affecting any other
    operator's agent (section 4: 'pausar agentes individuales').
    """
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    if payload.status == AgentStatus.RUNNING and agent.status != AgentStatus.RUNNING:
        # Reactivating clears whatever fault paused/errored it before —
        # the user has acknowledged it, section 3 "control de errores".
        agent.consecutive_errors = 0
        agent.last_error = None
    agent.status = payload.status
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return _to_agent_read(agent)


@router.post("/{agent_id}/run", response_model=AgentRunResult)
def run_agent_now(
    agent_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRunResult:
    """Collects this one agent right now, bypassing its configured
    interval/schedule — a manual override for testing or demoing the
    pipeline without waiting for the next scheduled tick. Does not
    require the agent to be RUNNING or the global scanner to be enabled:
    those gates are for the *automatic* schedule, not an explicit
    user-initiated request.
    """
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    now = datetime.now(timezone.utc)
    result = collect_for_agent(db, agent, now)
    if result.touched_event_markets:
        config = get_runtime_config(db)
        run_detection_tick(
            db,
            touched_event_markets=result.touched_event_markets,
            min_roi_percent=Decimal(str(config.min_roi_percent)),
            max_quote_age_seconds=DEFAULT_MAX_QUOTE_AGE_SECONDS,
            now=now,
        )
    db.commit()
    return AgentRunResult(
        agent_id=str(agent.id),
        success=result.success,
        quotes_collected=result.quotes_collected,
        error=result.error,
    )


@router.patch("/{agent_id}/configuration", response_model=AgentRead)
def update_agent_configuration(
    agent_id: uuid.UUID,
    payload: AgentConfigurationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRead:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.configuration is None:
        raise HTTPException(status_code=409, detail="Agent has no configuration")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agent.configuration, field, value)
    db.add(agent.configuration)
    db.commit()
    db.refresh(agent)
    return _to_agent_read(agent)
