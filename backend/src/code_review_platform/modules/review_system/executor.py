from __future__ import annotations

import atexit
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
import logging
import threading
from typing import Any

from flask import current_app

from .models import ReviewTask
from .task_service import ReviewTaskExecutor, ReviewTaskService

logger = logging.getLogger(__name__)


class ReviewPollingRunner:
    def __init__(self, app: Any) -> None:
        self._app = app
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            logger.info("review polling runner already running")
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="review-poller")
        self._thread.start()
        logger.info("review polling runner thread started", extra={"thread_name": self._thread.name})

    def stop(self) -> None:
        logger.info("review polling runner stop requested")
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        logger.info("review polling runner stopped")

    def _loop(self) -> None:
        with self._app.app_context():
            interval = float(current_app.config.get("REVIEW_TASK_POLL_INTERVAL_SECONDS", 1.0))
            max_concurrent_job = int(current_app.config.get("MAX_CONCURRENT_JOB", 5))
            executor = ReviewTaskExecutor()

            logger.info(
                "review polling loop started",
                extra={
                    "interval_seconds": interval,
                    "max_concurrent_job": max_concurrent_job,
                },
            )
            in_flight: set[Future[None]] = set()
            with ThreadPoolExecutor(max_workers=max_concurrent_job, thread_name_prefix="review-worker") as pool:
                while not self._stop_event.is_set():
                    try:
                        while len(in_flight) < max_concurrent_job:
                            task = ReviewTaskService.claim_next_waiting_task()
                            if task is None:
                                break
                            logger.debug("review task submitted to worker", extra={"task_id": task.id})
                            future = pool.submit(self._execute_task_in_worker, task.id, executor)
                            in_flight.add(future)

                        if not in_flight:
                            self._stop_event.wait(interval)
                            continue

                        done, pending = wait(
                            in_flight,
                            timeout=interval,
                            return_when=FIRST_COMPLETED,
                        )
                        in_flight = set(pending)
                        for future in done:
                            future.result()
                    except Exception:
                        logger.exception("review polling loop error")
                        self._stop_event.wait(interval)
            logger.info("review polling loop exited")

    def _execute_task_in_worker(self, task_id: int, executor: ReviewTaskExecutor) -> None:
        with self._app.app_context():
            task = ReviewTask.query.get(task_id)
            if task is None:
                logger.warning("review task missing when worker starts", extra={"task_id": task_id})
                return
            executor.execute_task(task)


def start_polling_if_enabled(app: Any) -> None:
    if app.config.get("TESTING"):
        logger.info("review polling runner skipped in testing mode")
        return
    if not app.config.get("REVIEW_TASK_POLLING_ENABLED", False):
        logger.info("review polling runner disabled by config")
        return

    runner = ReviewPollingRunner(app)
    runner.start()
    app.extensions["review_polling_runner"] = runner
    atexit.register(runner.stop)
    logger.info("review polling runner registered")
