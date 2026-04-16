from __future__ import annotations

import atexit
import threading
import time
from typing import Any

from flask import current_app

from .service import GitLabReviewReporter, ReviewTaskExecutor


class ReviewPollingRunner:
    def __init__(self, app: Any) -> None:
        self._app = app
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="review-poller")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _loop(self) -> None:
        with self._app.app_context():
            interval = float(current_app.config.get("REVIEW_TASK_POLL_INTERVAL_SECONDS", 1.0))
            batch_size = int(current_app.config.get("REVIEW_TASK_POLL_BATCH_SIZE", 20))
            reporter = GitLabReviewReporter(
                api_base_url=current_app.config.get("GITLAB_API_BASE_URL", "https://gitlab.com/api/v4"),
                access_token=current_app.config.get("GITLAB_ACCESS_TOKEN", ""),
            )
            executor = ReviewTaskExecutor(reporter=reporter)
            while not self._stop_event.is_set():
                processed = executor.run_once(batch_size=batch_size)
                if processed == 0:
                    self._stop_event.wait(interval)


def start_polling_if_enabled(app: Any) -> None:
    if app.config.get("TESTING"):
        return
    if not app.config.get("REVIEW_TASK_POLLING_ENABLED", False):
        return

    runner = ReviewPollingRunner(app)
    runner.start()
    app.extensions["review_polling_runner"] = runner
    atexit.register(runner.stop)