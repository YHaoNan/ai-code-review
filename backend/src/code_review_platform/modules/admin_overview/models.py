from __future__ import annotations

from datetime import datetime

from ...extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class ManagementDailySummary(TimestampMixin, db.Model):
    __tablename__ = "management_daily_summary"
    __table_args__ = (
        db.UniqueConstraint("summary_date", "scope_type", name="uq_mds_date_scope"),
        db.Index("idx_mds_scope_date", "scope_type", "summary_date"),
        db.Index("idx_mds_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    summary_date = db.Column(db.Date, nullable=False)
    scope_type = db.Column(db.String(32), nullable=False, default="platform")
    summary_markdown = db.Column(db.Text, nullable=False, default="")
    source_issue_count = db.Column(db.Integer, nullable=False, default=0)
    last_issue_cursor_created_at = db.Column(db.DateTime, nullable=True)
    last_issue_cursor_id = db.Column(db.Integer, nullable=True)
    last_generated_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(32), nullable=False, default="skipped")
    error_message = db.Column(db.Text, nullable=True)
