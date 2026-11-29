import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.agent import Agent
from app.schemas.agent import AgentConfigurationUpdate, AgentRead, AgentStatusUpdate

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentRead])
def list_agents(db: Session = Depends(get_db)) -> list[Agent]:
    return db.query(Agent).all()


@router.get("/{agent_id}", response_model=AgentRead)
def get_agent(agent_id: uuid.UUID, db: Session = Depends(get_db)) -> Agent:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.patch("/{agent_id}/status", response_model=AgentRead)
def update_agent_status(
    agent_id: uuid.UUID, payload: AgentStatusUpdate, db: Session = Depends(get_db)
) -> Agent:
    """Start/pause/stop a single agent without affecting any other
    operator's agent (section 4: 'pausar agentes individuales').
    """
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent.status = payload.status
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


@router.patch("/{agent_id}/configuration", response_model=AgentRead)
def update_agent_configuration(
    agent_id: uuid.UUID, payload: AgentConfigurationUpdate, db: Session = Depends(get_db)
) -> Agent:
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
    return agent
