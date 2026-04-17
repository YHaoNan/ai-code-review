from __future__ import annotations

import atexit
import logging
import threading
from typing import Any

from flask import current_app

from .service import DailySummaryJob, _normalize_now_shanghai

logger = logging.getLogger(__name__)


class DailySummaryRunner:
    def __init__(self, app: Any) -> None:
        self._app = app
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_trigger_key: tuple[str, int] | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            logger.info("daily summary runner already running")
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="daily-summary-runner")
        self._thread.start()
        logger.info("daily summary runner started", extra={"thread_name": self._thread.name})

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        logger.info("daily summary runner stopped")

    def _loop(self) -> None:
        with self._app.app_context():
            interval = float(current_app.config.get("DAILY_SUMMARY_POLL_INTERVAL_SECONDS", 30))
            job = DailySummaryJob()
            logger.info("daily summary runner loop started", extra={"interval_seconds": interval})

            while not self._stop_event.is_set():
                try:
                    now_sh = _normalize_now_shanghai(None)
                    trigger_key = (now_sh.date().isoformat(), now_sh.hour)
                    if job.should_trigger_at(now_sh) and self._last_trigger_key != trigger_key:
                        result = job.run_once(now=now_sh)
                        self._last_trigger_key = trigger_key
                        logger.info("daily summary run completed", extra={"result": result})
                except Exception:  # noqa: BLE001
                    logger.exception("daily summary runner loop error")
                self._stop_event.wait(interval)

            logger.info("daily summary runner loop exited")


def start_daily_summary_if_enabled(app: Any) -> None:
    if app.config.get("TESTING"):
        logger.info("daily summary runner skipped in testing mode")
        return
    if not app.config.get("DAILY_SUMMARY_JOB_ENABLED", True):
        logger.info("daily summary runner disabled by config")
        return

    runner = DailySummaryRunner(app)
    runner.start()
    app.extensions["daily_summary_runner"] = runner
    atexit.register(runner.stop)
    logger.info("daily summary runner registered")
