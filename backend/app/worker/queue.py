"""Analysis queue in Redis (RQ). The API enqueues; the worker (python -m app.worker) runs."""
import uuid
from functools import cache

from redis import Redis
from rq import Queue

from app.config import settings

QUEUE_NAME = "analysis"


@cache
def queue() -> Queue:
    return Queue(QUEUE_NAME, connection=Redis.from_url(settings().redis_url))


def enqueue_analysis(analysis_id: uuid.UUID) -> None:
    """Call after committing an analysis row in QUEUED state."""
    queue().enqueue("app.worker.tasks.analyze_image", str(analysis_id), job_timeout=300)
