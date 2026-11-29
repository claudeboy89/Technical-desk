from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.scanner import ScannerTickResult
from app.services.scanner import run_scanner_tick

router = APIRouter(prefix="/scanner", tags=["scanner"])


@router.post("/tick", response_model=ScannerTickResult)
def run_tick(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ScannerTickResult:
    """Manually runs one scanning cycle (collect + detect) right now,
    bypassing the Celery beat schedule — useful for environments where
    the beat/worker processes aren't running (e.g. this dev container) or
    to demo the pipeline on demand. In production this same work happens
    automatically every few seconds via the `scanner.tick` Celery task.
    """
    result = run_scanner_tick(db, now=datetime.now(timezone.utc))
    return ScannerTickResult(
        scanner_enabled=result.scanner_enabled,
        agents_considered=result.agents_considered,
        agents_run=result.agents_run,
        quotes_collected=sum(r.quotes_collected for r in result.collection_results),
        agents_failed=sum(1 for r in result.collection_results if not r.success),
        surebets_active=result.detection.surebets_active if result.detection else 0,
        surebets_expired=result.surebets_expired,
    )
