from datetime import datetime, timedelta, timezone

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import DateTime, event

db = SQLAlchemy()
migrate = Migrate()

SHANGHAI_TZ = timezone(timedelta(hours=8))


def _now_shanghai_naive() -> datetime:
    return datetime.now(SHANGHAI_TZ).replace(tzinfo=None)


def _coerce_datetime_value(value: object) -> object:
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        return value
    return value.astimezone(SHANGHAI_TZ).replace(tzinfo=None)


@event.listens_for(db.Model, "before_insert", propagate=True)
def _apply_datetime_defaults_before_insert(mapper, connection, target) -> None:  # noqa: ANN001
    now = _now_shanghai_naive()
    for column in mapper.columns:
        if not isinstance(column.type, DateTime):
            continue
        key = column.key
        value = getattr(target, key, None)
        if key == "created_at" and value is None:
            setattr(target, key, now)
            continue
        if key == "updated_at":
            setattr(target, key, now)
            continue
        coerced = _coerce_datetime_value(value)
        if coerced is not value:
            setattr(target, key, coerced)


@event.listens_for(db.Model, "before_update", propagate=True)
def _apply_datetime_defaults_before_update(mapper, connection, target) -> None:  # noqa: ANN001
    now = _now_shanghai_naive()
    for column in mapper.columns:
        if not isinstance(column.type, DateTime):
            continue
        key = column.key
        value = getattr(target, key, None)
        if key == "updated_at":
            setattr(target, key, now)
            continue
        coerced = _coerce_datetime_value(value)
        if coerced is not value:
            setattr(target, key, coerced)
