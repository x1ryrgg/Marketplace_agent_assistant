from celery import Celery
from celery.schedules import crontab

# poetry run celery -A backend.core.celery_app worker --loglevel=info --pool=solo
# poetry run celery -A backend.core.celery_app flower
# poetry run celery -A backend.core.celery_app beat --loglevel=info

app = Celery(
    "marketplace_agent",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
    include=['backend.agent.tasks']
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    enable_utc=True,
    task_track_started=True,
)

app.conf.beat_schedule = {
    'enqueue-expired-requests': {
        'task': 'marketplace_agent.enqueue_expired_chat_requests',
        'schedule': crontab(minute='*'),  # каждую минуту
    },
}