from __future__ import annotations

from datetime import datetime

from ...extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class IssueCategory(TimestampMixin, db.Model):
    __tablename__ = "cfg_issue_categories"
    __table_args__ = (db.Index("idx_cfg_issue_category_name", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False, unique=True)
    prompt = db.Column(db.Text, nullable=False)
    color = db.Column(db.String(32), nullable=False)


class SeverityLevel(TimestampMixin, db.Model):
    __tablename__ = "cfg_severity_levels"
    __table_args__ = (db.Index("idx_cfg_severity_name", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False, unique=True)
    prompt = db.Column(db.Text, nullable=False)
    color = db.Column(db.String(32), nullable=False)


class Rule(TimestampMixin, db.Model):
    __tablename__ = "cfg_rules"
    __table_args__ = (db.Index("idx_cfg_rule_name", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False, unique=True)
    summary = db.Column(db.Text, nullable=False)
    exclude_file_patterns = db.Column(db.JSON, nullable=False, default=list)
    content = db.Column(db.Text, nullable=False)


class RuleTag(TimestampMixin, db.Model):
    __tablename__ = "cfg_rule_tags"
    __table_args__ = (db.Index("idx_cfg_rule_tag_name", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False, unique=True)


class RuleTagRelation(db.Model):
    __tablename__ = "cfg_rule_tag_relations"
    __table_args__ = (
        db.UniqueConstraint("rule_id", "tag_id", name="uq_cfg_rule_tag_rel"),
        db.Index("idx_cfg_rule_tag_rel_rule", "rule_id"),
        db.Index("idx_cfg_rule_tag_rel_tag", "tag_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(
        db.Integer, db.ForeignKey("cfg_rules.id", ondelete="CASCADE"), nullable=False
    )
    tag_id = db.Column(
        db.Integer, db.ForeignKey("cfg_rule_tags.id", ondelete="CASCADE"), nullable=False
    )


class RuleReference(db.Model):
    __tablename__ = "cfg_rule_references"
    __table_args__ = (
        db.Index("idx_cfg_rule_ref_rule", "rule_id"),
        db.Index("idx_cfg_rule_ref_source", "source_type", "source_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(
        db.Integer, db.ForeignKey("cfg_rules.id", ondelete="CASCADE"), nullable=False
    )
    source_type = db.Column(db.String(64), nullable=False)
    source_id = db.Column(db.String(64), nullable=False)


class OtherConfig(TimestampMixin, db.Model):
    __tablename__ = "cfg_other_configs"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.JSON, nullable=False, default=list)
