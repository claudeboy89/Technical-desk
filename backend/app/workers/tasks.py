"""Celery entry point for the scanning pipeline (section 4/6). The task
itself only owns a DB session and calls into app.services.scanner, which
has no Celery dependency and is what the test suite calls directly.
"""

from __future__ import annotations

from app.db.session import SessionLocal
from app.services.scanner import run_scanner_tick
from app.workers.celery_app import celery_app


@celery_app.task(name="scanner.tick")
def scanner_tick() -> dict:
    db = SessionLocal()
    try:
        result = run_scanner_tick(db)
        return {
            "scanner_enabled": result.scanner_enabled,
            "agents_considered": result.agents_considered,
            "agents_run": result.agents_run,
            "quotes_collected": sum(r.quotes_collected for r in result.collection_results),
            "agents_failed": sum(1 for r in result.collection_results if not r.success),
            "surebets_active": result.detection.surebets_active if result.detection else 0,
            "surebets_expired": result.surebets_expired,
        }
    finally:
        db.close()
