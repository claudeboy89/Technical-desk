from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "surebet_scanner",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json")

# A single beat entry drives the whole scanner (section 4): every 5
# seconds (the smallest resolution any agent's configurable interval —
# 15s/30s/60s/3min/5min/custom — could need) app.services.scanner decides
# which agents are actually due to run, so changing an agent's interval
# in AgentConfiguration takes effect immediately without touching this
# schedule. Run with: celery -A app.workers.celery_app beat
celery_app.conf.beat_schedule = {
    "scanner-tick": {
        "task": "scanner.tick",
        "schedule": 5.0,
    }
}
