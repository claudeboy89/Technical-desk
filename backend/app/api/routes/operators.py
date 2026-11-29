import re
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.agent import Agent, AgentConfiguration
from app.models.audit_log import AuditLog
from app.models.enums import AgentStatus
from app.models.operator import Operator
from app.models.user import User
from app.schemas.operator import OperatorCreate, OperatorRead, OperatorUpdate

router = APIRouter(prefix="/operators", tags=["operators"])


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@router.get("", response_model=list[OperatorRead])
def list_operators(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Operator]:
    return db.query(Operator).order_by(Operator.name).all()


@router.post("", response_model=OperatorRead, status_code=201)
def create_operator(
    payload: OperatorCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Operator:
    """Create an operator and, per section 3, its logical agent instance
    and default configuration in the same step.
    """
    slug = payload.slug or _slugify(payload.name)
    if db.query(Operator).filter(Operator.slug == slug).first():
        raise HTTPException(status_code=409, detail=f"Operator slug '{slug}' already exists")

    operator = Operator(slug=slug, **payload.model_dump(exclude={"slug"}))
    db.add(operator)
    db.flush()

    agent = Agent(operator_id=operator.id, status=AgentStatus.STOPPED)
    db.add(agent)
    db.flush()

    db.add(AgentConfiguration(agent_id=agent.id))
    db.commit()
    db.refresh(operator)
    return operator


@router.patch("/{operator_id}", response_model=OperatorRead)
def update_operator(
    operator_id: uuid.UUID,
    payload: OperatorUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Operator:
    operator = db.get(Operator, operator_id)
    if operator is None:
        raise HTTPException(status_code=404, detail="Operator not found")
    changes = payload.model_dump(exclude_unset=True)
    if "connector_verified" in changes and changes["connector_verified"] != operator.connector_verified:
        # This flag is the human sign-off that gates real money ever
        # moving through this operator's connector (section 17 Fase 7) —
        # every change to it is audited, not just silently applied.
        db.add(
            AuditLog(
                user_id=user.id,
                action="connector_verified_changed",
                entity_type="operator",
                entity_id=str(operator.id),
                details={
                    "operator_slug": operator.slug,
                    "from": operator.connector_verified,
                    "to": changes["connector_verified"],
                },
            )
        )
    for field, value in changes.items():
        setattr(operator, field, value)
    db.add(operator)
    db.commit()
    db.refresh(operator)
    return operator


@router.delete("/{operator_id}", status_code=204)
def delete_operator(
    operator_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    operator = db.get(Operator, operator_id)
    if operator is None:
        raise HTTPException(status_code=404, detail="Operator not found")
    db.delete(operator)
    db.commit()
