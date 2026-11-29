import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.enums import ExecutionStatus
from app.models.execution import Execution
from app.models.surebet import Surebet
from app.models.user import User
from app.schemas.execution import (
    CoverageAlternativeRead,
    ExecutionCreate,
    ExecutionRead,
    ExecutionReconcileRead,
    ExposureRead,
)
from app.services import execution_manager
from app.services.bankroll_service import InsufficientCapitalError
from app.services.execution_manager import ExecutionStateError
from app.services.runtime_config import get_runtime_config
from app.services.surebet_engine import SurebetValidationError

router = APIRouter(prefix="/executions", tags=["executions"])


def _get_owned_execution_or_404(db: Session, execution_id: uuid.UUID, user: User) -> Execution:
    """Fetches an execution owned by the current user. A 404 — not a 403
    — is returned for an execution that belongs to someone else, so a
    caller can't use this endpoint to confirm another user's execution
    IDs exist.
    """
    execution = db.get(Execution, execution_id)
    if execution is None or execution.user_id != user.id:
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution


@router.get("", response_model=list[ExecutionRead])
def list_executions(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Execution]:
    return (
        db.query(Execution)
        .filter(Execution.user_id == user.id)
        .order_by(Execution.created_at.desc())
        .all()
    )


@router.get("/{execution_id}", response_model=ExecutionRead)
def get_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    return _get_owned_execution_or_404(db, execution_id, user)


@router.post("", response_model=ExecutionRead, status_code=201)
def create_execution(
    payload: ExecutionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Etapa 1: seleccion."""
    surebet = db.get(Surebet, payload.surebet_id)
    if surebet is None:
        raise HTTPException(status_code=404, detail="Surebet not found")
    try:
        execution = execution_manager.select_surebet(db, user.id, surebet, payload.capital)
    except SurebetValidationError as exc:
        raise HTTPException(status_code=409, detail=f"{exc.reason}: {exc.detail}") from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/validate", response_model=ExecutionRead)
def validate_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Etapa 2 + 3: validacion y calculo."""
    execution = _get_owned_execution_or_404(db, execution_id, user)
    config = get_runtime_config(db)
    try:
        execution_manager.validate_execution(db, execution, min_roi_percent=config.min_roi_percent)
    except SurebetValidationError as exc:
        db.commit()
        raise HTTPException(status_code=422, detail=f"{exc.reason}: {exc.detail}") from exc
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/prepare", response_model=ExecutionRead)
def prepare_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Etapa 4: preparacion."""
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.prepare_execution(db, execution)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/authorize", response_model=ExecutionRead)
def authorize_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Etapa 5: autorizacion explicita del usuario. Ninguna apuesta se
    envia sin pasar por este endpoint.
    """
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.authorize_execution(db, execution, user.id)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InsufficientCapitalError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/submit", response_model=ExecutionRead)
def submit_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Etapa 6: envio. Solo intenta las patas aun no resueltas; nunca
    reenvia una pata cuyo resultado ya se conoce o esta pendiente.
    """
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.submit_execution(db, execution)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/reconcile", response_model=ExecutionReconcileRead)
def reconcile_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExecutionReconcileRead:
    """Etapa 7: seguimiento. Consulta el estado real de las patas aun
    pendientes/desconocidas sin reenviar nada, y expone la exposicion y
    alternativas de cobertura si la operacion quedo parcial (seccion 9).
    """
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.reconcile_execution(db, execution)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)

    exposure = None
    alternatives: list[CoverageAlternativeRead] = []
    if execution.status == ExecutionStatus.PARTIAL:
        exposure = ExposureRead(**execution_manager.compute_exposure(execution).__dict__)
        alternatives = [
            CoverageAlternativeRead(**alt.__dict__)
            for alt in execution_manager.find_coverage_alternatives(db, execution)
        ]
    return ExecutionReconcileRead(execution=execution, exposure=exposure, coverage_alternatives=alternatives)


@router.post("/{execution_id}/cancel", response_model=ExecutionRead)
def cancel_execution(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.cancel_execution(db, execution)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.post("/{execution_id}/close-with-exposure", response_model=ExecutionRead)
def close_with_exposure(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    """Cierra una ejecucion PARCIAL dejando constancia de la exposicion
    sin cobertura, tras que el usuario decide no autorizar una apuesta
    adicional (seccion 9, puntos 5-7).
    """
    execution = _get_owned_execution_or_404(db, execution_id, user)
    try:
        execution_manager.close_with_exposure(db, execution)
    except ExecutionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(execution)
    return execution


@router.get("/{execution_id}/exposure", response_model=ExposureRead)
def get_exposure(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExposureRead:
    execution = _get_owned_execution_or_404(db, execution_id, user)
    return ExposureRead(**execution_manager.compute_exposure(execution).__dict__)


@router.get("/{execution_id}/coverage-alternatives", response_model=list[CoverageAlternativeRead])
def get_coverage_alternatives(
    execution_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CoverageAlternativeRead]:
    execution = _get_owned_execution_or_404(db, execution_id, user)
    return [
        CoverageAlternativeRead(**alt.__dict__)
        for alt in execution_manager.find_coverage_alternatives(db, execution)
    ]
