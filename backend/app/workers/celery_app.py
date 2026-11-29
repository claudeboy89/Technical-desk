from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("surebet_scanner", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json")

# Per-operator collector tasks and the scheduled beat entries that poll each
# agent at its configured interval are implemented in Fase 6 and registered
# here via celery_app.autodiscover_tasks() / conf.beat_schedule once the
# agent execution loop exists. No tasks are registered yet.
