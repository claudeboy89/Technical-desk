from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import get_settings
from app.models.user import User
from app.schemas.config import RuntimeConfigRead, RuntimeConfigUpdate
from app.services.runtime_config import get_runtime_config

router = APIRouter(prefix="/config", tags=["config"])


@router.get("", response_model=RuntimeConfigRead)
def read_config(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> RuntimeConfigRead:
    config = get_runtime_config(db)
    settings = get_settings()
    return RuntimeConfigRead(
        scanner_enabled=config.scanner_enabled,
        prematch_scan_interval_seconds=config.prematch_scan_interval_seconds,
        live_scan_interval_seconds=config.live_scan_interval_seconds,
        min_roi_percent=float(config.min_roi_percent),
        default_stake_cop=float(config.default_stake_cop),
        real_execution_enabled=settings.real_execution_enabled,
    )


@router.put("", response_model=RuntimeConfigRead)
def update_config(
    payload: RuntimeConfigUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RuntimeConfigRead:
    config = get_runtime_config(db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(config, field, value)
    db.add(config)
    db.commit()
    db.refresh(config)
    settings = get_settings()
    return RuntimeConfigRead(
        scanner_enabled=config.scanner_enabled,
        prematch_scan_interval_seconds=config.prematch_scan_interval_seconds,
        live_scan_interval_seconds=config.live_scan_interval_seconds,
        min_roi_percent=float(config.min_roi_percent),
        default_stake_cop=float(config.default_stake_cop),
        real_execution_enabled=settings.real_execution_enabled,
    )
