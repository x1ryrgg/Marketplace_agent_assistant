#!/bin/sh
# Точка входа контейнера: первый аргумент выбирает роль сервиса.
set -e

case "$1" in
    api)
        echo "Применяем миграции Alembic..."
        alembic -c backend/alembic.ini upgrade head

        echo "Запускаем FastAPI..."
        exec uvicorn backend.main:app \
            --host 0.0.0.0 \
            --port 8000
        ;;

    worker)
        echo "Запускаем Celery Worker..."
        exec celery \
            -A backend.core.celery_app:app \
            worker \
            --loglevel=info \
            --concurrency="${WORKER_CONCURRENCY:-1}"
        ;;

    beat)
        echo "Запускаем Celery Beat..."
        exec celery \
            -A backend.core.celery_app:app \
            beat \
            --loglevel=info \
            --schedule=/var/lib/celery/celerybeat-schedule
        ;;

    flower)
        echo "Запускаем Flower..."
        exec celery \
            -A backend.core.celery_app:app \
            flower \
            --port=5555
        ;;

    *)
        exec "$@"
        ;;
esac