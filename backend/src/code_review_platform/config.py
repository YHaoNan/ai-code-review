from __future__ import annotations

import os
from urllib.parse import quote_plus

from dotenv import load_dotenv


def _read_positive_int(name: str, default: str) -> int:
    value = int(os.getenv(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _read_ratio(name: str, default: str) -> float:
    value = float(os.getenv(name, default))
    if value <= 0 or value > 1:
        raise ValueError(f"{name} must be in (0,1]")
    return value


def build_mysql_url() -> str:
    db_host = os.getenv("DB_HOST", "127.0.0.1")
    db_port = os.getenv("DB_PORT", "3306")
    db_user = os.getenv("DB_USER", "<user>")
    db_password = os.getenv("DB_PASSWORD", "<password>")
    db_name = os.getenv("DB_NAME", "code_review_platform")
    db_charset = os.getenv("DB_CHARSET", "utf8mb4")
    return (
        f"mysql+pymysql://{quote_plus(db_user)}:{quote_plus(db_password)}"
        f"@{db_host}:{db_port}/{db_name}?charset={db_charset}"
    )


def _build_engine_options(database_uri: str, db_time_zone: str) -> dict[str, object]:
    if database_uri.startswith("sqlite"):
        return {}

    options: dict[str, object] = {
        "pool_pre_ping": True,
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
        "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "10")),
    }
    if database_uri.startswith("mysql+"):
        options["connect_args"] = {"init_command": f"SET time_zone='{db_time_zone}'"}
    return options


def load_settings(overrides: dict[str, object] | None = None) -> dict[str, object]:
    load_dotenv(override=False)

    database_uri = build_mysql_url()
    db_time_zone = os.getenv("DB_TIME_ZONE", "+08:00")
    settings: dict[str, object] = {
        "APP_ENV": os.getenv("APP_ENV", "development"),
        "APP_HOST": os.getenv("APP_HOST", "0.0.0.0"),
        "APP_PORT": int(os.getenv("APP_PORT", "5000")),
        "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO"),
        "APP_TIMEZONE": os.getenv("APP_TIMEZONE", "Asia/Shanghai"),
        "DB_HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(os.getenv("DB_PORT", "3306")),
        "DB_USER": os.getenv("DB_USER", "<user>"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD", "<password>"),
        "DB_NAME": os.getenv("DB_NAME", "code_review_platform"),
        "DB_CHARSET": os.getenv("DB_CHARSET", "utf8mb4"),
        "DB_TIME_ZONE": db_time_zone,
        "DATABASE_URL": database_uri,
        "SQLALCHEMY_DATABASE_URI": database_uri,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": _build_engine_options(database_uri, db_time_zone),
        "GITLAB_WEBHOOK_TOKEN": os.getenv("GITLAB_WEBHOOK_TOKEN", ""),
        "GITLAB_ACCESS_TOKEN": os.getenv("GITLAB_ACCESS_TOKEN", ""),
        "GITLAB_API_BASE_URL": os.getenv("GITLAB_API_BASE_URL", "https://gitlab.com/api/v4"),
        "REVIEW_TASK_POLLING_ENABLED": os.getenv("REVIEW_TASK_POLLING_ENABLED", "false").lower() == "true",
        "REVIEW_TASK_POLL_INTERVAL_SECONDS": float(os.getenv("REVIEW_TASK_POLL_INTERVAL_SECONDS", "1")),
        "REVIEW_TASK_POLL_BATCH_SIZE": _read_positive_int("REVIEW_TASK_POLL_BATCH_SIZE", "20"),
        "MAX_FILE_ISSUE": _read_positive_int("MAX_FILE_ISSUE", "10"),
        "MAX_PR_ISSUE": _read_positive_int("MAX_PR_ISSUE", "200"),
        "MAX_FILE_SLICE": _read_positive_int("MAX_FILE_SLICE", "4"),
        "MODEL_CONTEXT_SAFE_RATIO": _read_ratio("MODEL_CONTEXT_SAFE_RATIO", "0.8"),
        "MAX_CONCURRENT_JOB": _read_positive_int("MAX_CONCURRENT_JOB", "5"),
        "MAX_CONCURRENT_REVIEW": _read_positive_int("MAX_CONCURRENT_REVIEW", "10"),
        "REVIEW_MODEL_BASE_URL": os.getenv("REVIEW_MODEL_BASE_URL", "https://api.openai.com/v1"),
        "REVIEW_MODEL_API_KEY": os.getenv("REVIEW_MODEL_API_KEY", ""),
        "REVIEW_MODEL_NAME": os.getenv("REVIEW_MODEL_NAME", "gpt-4o-mini"),
        "REVIEW_MODEL_MAX_CONTEXT_TOKENS": _read_positive_int("REVIEW_MODEL_MAX_CONTEXT_TOKENS", "128000"),
        "DAILY_SUMMARY_JOB_ENABLED": os.getenv("DAILY_SUMMARY_JOB_ENABLED", "true").lower() == "true",
        "DAILY_SUMMARY_POLL_INTERVAL_SECONDS": float(
            os.getenv("DAILY_SUMMARY_POLL_INTERVAL_SECONDS", "30")
        ),
        "REPO_STORAGE_PATH": os.getenv("REPO_STORAGE_PATH", "/tmp/code-review-repos"),
        "REPO_CLONE_TIMEOUT_SECONDS": _read_positive_int("REPO_CLONE_TIMEOUT_SECONDS", "300"),
    }

    if overrides:
        settings.update(overrides)
    settings["SQLALCHEMY_ENGINE_OPTIONS"] = _build_engine_options(
        str(settings["SQLALCHEMY_DATABASE_URI"]),
        str(settings.get("DB_TIME_ZONE", db_time_zone)),
    )

    return settings
