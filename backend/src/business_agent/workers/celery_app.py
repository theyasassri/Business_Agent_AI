"""Celery application and Celery Beat periodic schedule."""

from celery import Celery

from business_agent.config import get_settings

settings = get_settings()

celery_app = Celery(
    "business_agent",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["business_agent.workers.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "scan-promise-reminders": {
            "task": "business_agent.workers.tasks.scan_due_reminders_task",
            "schedule": float(settings.REMINDER_SCAN_INTERVAL_SECONDS),
        }
    },
)
