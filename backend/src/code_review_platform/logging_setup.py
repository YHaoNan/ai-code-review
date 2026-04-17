from __future__ import annotations

import logging
from logging.config import dictConfig
from typing import Any


class KeyValueFormatter(logging.Formatter):
    RESERVED = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "asctime",
        "message",
    }

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        extras: list[str] = []
        for key, value in sorted(record.__dict__.items()):
            if key in self.RESERVED or key.startswith("_"):
                continue
            extras.append(f"{key}={value}")
        if extras:
            return f"{base} | {' '.join(extras)}"
        return base


def configure_logging(settings: dict[str, Any]) -> None:
    log_level = str(settings.get("LOG_LEVEL", "INFO")).upper()
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "keyvalue": {
                    "()": "code_review_platform.logging_setup.KeyValueFormatter",
                    "format": "%(asctime)s %(levelname)s [%(name)s] %(message)s",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "keyvalue",
                }
            },
            "root": {
                "level": log_level,
                "handlers": ["console"],
            },
        }
    )
