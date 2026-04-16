from __future__ import annotations

import os
from urllib.parse import quote_plus

from dotenv import load_dotenv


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


def load_settings(overrides: dict[str, object] | None = None) -> dict[str, object]:
    load_dotenv(override=False)

    settings: dict[str, object] = {
        "APP_ENV": os.getenv("APP_ENV", "development"),
        "APP_HOST": os.getenv("APP_HOST", "127.0.0.1"),
        "APP_PORT": int(os.getenv("APP_PORT", "5000")),
        "DB_HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(os.getenv("DB_PORT", "3306")),
        "DB_USER": os.getenv("DB_USER", "<user>"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD", "<password>"),
        "DB_NAME": os.getenv("DB_NAME", "code_review_platform"),
        "DB_CHARSET": os.getenv("DB_CHARSET", "utf8mb4"),
        "DATABASE_URL": build_mysql_url(),
        "SQLALCHEMY_DATABASE_URI": build_mysql_url(),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {
            "pool_pre_ping": True,
            "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
            "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
            "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "10")),
        },
        "GITLAB_WEBHOOK_TOKEN": os.getenv("GITLAB_WEBHOOK_TOKEN", ""),
        "GITLAB_ACCESS_TOKEN": os.getenv("GITLAB_ACCESS_TOKEN", ""),
        "GITLAB_API_BASE_URL": os.getenv("GITLAB_API_BASE_URL", "https://gitlab.com/api/v4"),
        "REVIEW_TASK_POLLING_ENABLED": os.getenv("REVIEW_TASK_POLLING_ENABLED", "false").lower() == "true",
        "REVIEW_TASK_POLL_INTERVAL_SECONDS": float(os.getenv("REVIEW_TASK_POLL_INTERVAL_SECONDS", "1")),
        "REVIEW_TASK_POLL_BATCH_SIZE": int(os.getenv("REVIEW_TASK_POLL_BATCH_SIZE", "20")),
    }

    if overrides:
        settings.update(overrides)

    return settings
