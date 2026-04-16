from __future__ import annotations

from datetime import datetime

from ...extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Project(TimestampMixin, db.Model):
    __tablename__ = "pm_projects"
    __table_args__ = (
        db.Index("idx_pm_project_name", "name"),
        db.Index("idx_pm_project_repo_url", "repo_url"),
        db.Index("idx_pm_project_updated_at", "updated_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    repo_url = db.Column(db.String(500), nullable=False)
    repo_provider = db.Column(db.String(32), nullable=False, default="GITLAB")
    deleted_at = db.Column(db.DateTime, nullable=True)


class Tag(TimestampMixin, db.Model):
    __tablename__ = "pm_tags"
    __table_args__ = (
        db.Index("idx_pm_tag_biz_type_name", "biz_type", "name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    biz_type = db.Column(db.String(32), nullable=False)


class ProjectTagRelation(TimestampMixin, db.Model):
    __tablename__ = "pm_project_tag_relations"
    __table_args__ = (
        db.Index("idx_pm_project_tag_rel_project", "project_id"),
        db.Index("idx_pm_project_tag_rel_tag", "tag_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("pm_projects.id", ondelete="CASCADE"), nullable=False
    )
    tag_id = db.Column(
        db.Integer, db.ForeignKey("pm_tags.id", ondelete="CASCADE"), nullable=False
    )


class ProjectRule(TimestampMixin, db.Model):
    __tablename__ = "pm_project_rules"
    __table_args__ = (
        db.Index("idx_pm_project_rule_project", "project_id"),
        db.Index("idx_pm_project_rule_rule", "rule_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("pm_projects.id", ondelete="CASCADE"), nullable=False
    )
    rule_id = db.Column(db.Integer, nullable=False)


class ProjectIssueCategory(TimestampMixin, db.Model):
    __tablename__ = "pm_project_issue_categories"
    __table_args__ = (
        db.Index("idx_pm_project_issue_category_project", "project_id"),
        db.Index("idx_pm_project_issue_category_issue", "issue_category_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("pm_projects.id", ondelete="CASCADE"), nullable=False
    )
    issue_category_id = db.Column(db.Integer, nullable=False)
    prompt = db.Column(db.String(2000), nullable=False)


class ProjectSeverityLevel(TimestampMixin, db.Model):
    __tablename__ = "pm_project_severity_levels"
    __table_args__ = (
        db.Index("idx_pm_project_severity_level_project", "project_id"),
        db.Index("idx_pm_project_severity_level_severity", "severity_level_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("pm_projects.id", ondelete="CASCADE"), nullable=False
    )
    severity_level_id = db.Column(db.Integer, nullable=False)
    prompt = db.Column(db.String(2000), nullable=False)


class ProjectPR(TimestampMixin, db.Model):
    __tablename__ = "pm_project_prs"
    __table_args__ = (
        db.Index("idx_pm_project_pr_project", "project_id"),
        db.Index("idx_pm_project_pr_updated_at", "updated_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("pm_projects.id", ondelete="CASCADE"), nullable=False
    )
    external_pr_id = db.Column(db.String(128), nullable=False)
    title = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(32), nullable=False)
    url = db.Column(db.String(1000), nullable=False)
