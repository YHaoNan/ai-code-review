"""remove foreign key constraints globally

Revision ID: e8c1a4f9d2b7
Revises: b4f1b0e0b6e2
Create Date: 2026-04-16 15:20:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "e8c1a4f9d2b7"
down_revision = "b4f1b0e0b6e2"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table_name in inspector.get_table_names():
        for fk in inspector.get_foreign_keys(table_name):
            fk_name = fk.get("name")
            if not fk_name:
                continue
            op.drop_constraint(fk_name, table_name, type_="foreignkey")


def downgrade():
    op.create_foreign_key(
        "fk_cfg_rule_references_rule_id",
        "cfg_rule_references",
        "cfg_rules",
        ["rule_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_cfg_rule_tag_rel_rule_id",
        "cfg_rule_tag_relations",
        "cfg_rules",
        ["rule_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_cfg_rule_tag_rel_tag_id",
        "cfg_rule_tag_relations",
        "cfg_rule_tags",
        ["tag_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_pm_project_tag_rel_project_id",
        "pm_project_tag_relations",
        "pm_projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_pm_project_tag_rel_tag_id",
        "pm_project_tag_relations",
        "pm_tags",
        ["tag_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_pm_project_rules_project_id",
        "pm_project_rules",
        "pm_projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_pm_project_issue_categories_project_id",
        "pm_project_issue_categories",
        "pm_projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_pm_project_severity_levels_project_id",
        "pm_project_severity_levels",
        "pm_projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_pm_project_prs_project_id",
        "pm_project_prs",
        "pm_projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_cr_review_tasks_pr_id",
        "cr_review_tasks",
        "cr_pull_requests",
        ["pr_id"],
        ["id"],
        ondelete="CASCADE",
    )