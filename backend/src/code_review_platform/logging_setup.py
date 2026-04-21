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


class MaxLevelFilter(logging.Filter):
    def __init__(self, max_level: int) -> None:
        super().__init__()
        self.max_level = max_level

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno <= self.max_level


class MinLevelFilter(logging.Filter):
    def __init__(self, min_level: int) -> None:
        super().__init__()
        self.min_level = min_level

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= self.min_level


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
            "filters": {
                "max_warning": {
                    "()": "code_review_platform.logging_setup.MaxLevelFilter",
                    "max_level": logging.WARNING,
                },
                "min_error": {
                    "()": "code_review_platform.logging_setup.MinLevelFilter",
                    "min_level": logging.ERROR,
                },
            },
            "handlers": {
                "stdout": {
                    "class": "logging.StreamHandler",
                    "formatter": "keyvalue",
                    "stream": "ext://sys.stdout",
                    "filters": ["max_warning"],
                },
                "stderr": {
                    "class": "logging.StreamHandler",
                    "formatter": "keyvalue",
                    "stream": "ext://sys.stderr",
                    "filters": ["min_error"],
                },
            },
            "root": {
                "level": log_level,
                "handlers": ["stdout", "stderr"],
            },
        }
    )
