from __future__ import annotations

from datetime import datetime

from ...extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class PullRequest(TimestampMixin, db.Model):
    __tablename__ = "cr_pull_requests"
    __table_args__ = (
        db.UniqueConstraint(
            "source_type",
            "repo_external_id",
            "pr_external_id",
            name="uq_cr_pr_source_repo_pr",
        ),
        db.Index("idx_cr_pr_status", "status"),
        db.Index("idx_cr_pr_updated_at", "updated_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    source_type = db.Column(db.String(32), nullable=False)
    repo_external_id = db.Column(db.String(64), nullable=False)
    pr_external_id = db.Column(db.String(64), nullable=False)
    pr_iid = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(500), nullable=False)
    web_url = db.Column(db.String(1000), nullable=False)
    author_username = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(32), nullable=False, default="OPEN")
    connector_payload_json = db.Column(db.JSON, nullable=False, default=dict)


class ReviewTask(TimestampMixin, db.Model):
    __tablename__ = "cr_review_tasks"
    __table_args__ = (
        db.UniqueConstraint("idempotency_key", name="uq_cr_task_idempotency_key"),
        db.Index("idx_cr_task_status_created", "status", "created_at"),
        db.Index("idx_cr_task_pr", "pr_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    pr_id = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="WAITING")
    payload_json = db.Column(db.JSON, nullable=False, default=dict)
    idempotency_key = db.Column(db.String(255), nullable=False)
    result_markdown = db.Column(db.Text, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    last_attempt_at = db.Column(db.DateTime, nullable=True)
    reported_at = db.Column(db.DateTime, nullable=True)
    report_fingerprint = db.Column(db.String(128), nullable=True)
