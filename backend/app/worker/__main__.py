"""python -m app.worker  (needs the [ml] extra)

SimpleWorker + TimerDeathPenalty: no fork and no SIGALRM, so it also runs on Windows.
"""
from rq import SimpleWorker
from rq.timeouts import TimerDeathPenalty

from app.worker.queue import queue


class Worker(SimpleWorker):
    death_penalty_class = TimerDeathPenalty


if __name__ == "__main__":
    q = queue()
    Worker([q], connection=q.connection).work()
