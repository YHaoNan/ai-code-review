from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .extensions import db


def _validate_mysql_url(database_url: str | None) -> None:
    if not database_url:
        raise ValueError("DATABASE_URL is required")
    if not database_url.startswith("mysql+pymysql://"):
        raise ValueError("DATABASE_URL must use mysql+pymysql scheme")


def probe_database() -> dict[str, object]:
    try:
        database_url = db.engine.url.render_as_string(hide_password=False)
        _validate_mysql_url(database_url)
        with db.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"ok": True, "status": "up"}
    except (SQLAlchemyError, ValueError) as exc:
        return {"ok": False, "status": "down", "error": str(exc)}
