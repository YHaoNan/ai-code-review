"""add project management tables

Revision ID: 2f5a14c8e2c1
Revises: 7936f97e7765
Create Date: 2026-04-16 11:10:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "2f5a14c8e2c1"
down_revision = "7936f97e7765"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pm_projects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("repo_url", sa.String(length=500), nullable=False),
        sa.Column("repo_provider", sa.String(length=32), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_projects", schema=None) as batch_op:
        batch_op.create_index("idx_pm_project_name", ["name"], unique=False)
        batch_op.create_index("idx_pm_project_repo_url", ["repo_url"], unique=False)
        batch_op.create_index("idx_pm_project_updated_at", ["updated_at"], unique=False)

    op.create_table(
        "pm_tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("biz_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_tags", schema=None) as batch_op:
        batch_op.create_index("idx_pm_tag_biz_type_name", ["biz_type", "name"], unique=False)

    op.create_table(
        "pm_project_tag_relations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["pm_projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["pm_tags.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_project_tag_relations", schema=None) as batch_op:
        batch_op.create_index("idx_pm_project_tag_rel_project", ["project_id"], unique=False)
        batch_op.create_index("idx_pm_project_tag_rel_tag", ["tag_id"], unique=False)

    op.create_table(
        "pm_project_rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["pm_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_project_rules", schema=None) as batch_op:
        batch_op.create_index("idx_pm_project_rule_project", ["project_id"], unique=False)
        batch_op.create_index("idx_pm_project_rule_rule", ["rule_id"], unique=False)

    op.create_table(
        "pm_project_issue_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("issue_category_id", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.String(length=2000), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["pm_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_project_issue_categories", schema=None) as batch_op:
        batch_op.create_index(
            "idx_pm_project_issue_category_project", ["project_id"], unique=False
        )
        batch_op.create_index(
            "idx_pm_project_issue_category_issue", ["issue_category_id"], unique=False
        )

    op.create_table(
        "pm_project_severity_levels",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("severity_level_id", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.String(length=2000), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["pm_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_project_severity_levels", schema=None) as batch_op:
        batch_op.create_index(
            "idx_pm_project_severity_level_project", ["project_id"], unique=False
        )
        batch_op.create_index(
            "idx_pm_project_severity_level_severity", ["severity_level_id"], unique=False
        )

    op.create_table(
        "pm_project_prs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("external_pr_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["pm_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pm_project_prs", schema=None) as batch_op:
        batch_op.create_index("idx_pm_project_pr_project", ["project_id"], unique=False)
        batch_op.create_index("idx_pm_project_pr_updated_at", ["updated_at"], unique=False)


def downgrade():
    with op.batch_alter_table("pm_project_prs", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_pr_updated_at")
        batch_op.drop_index("idx_pm_project_pr_project")
    op.drop_table("pm_project_prs")

    with op.batch_alter_table("pm_project_severity_levels", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_severity_level_severity")
        batch_op.drop_index("idx_pm_project_severity_level_project")
    op.drop_table("pm_project_severity_levels")

    with op.batch_alter_table("pm_project_issue_categories", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_issue_category_issue")
        batch_op.drop_index("idx_pm_project_issue_category_project")
    op.drop_table("pm_project_issue_categories")

    with op.batch_alter_table("pm_project_rules", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_rule_rule")
        batch_op.drop_index("idx_pm_project_rule_project")
    op.drop_table("pm_project_rules")

    with op.batch_alter_table("pm_project_tag_relations", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_tag_rel_tag")
        batch_op.drop_index("idx_pm_project_tag_rel_project")
    op.drop_table("pm_project_tag_relations")

    with op.batch_alter_table("pm_tags", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_tag_biz_type_name")
    op.drop_table("pm_tags")

    with op.batch_alter_table("pm_projects", schema=None) as batch_op:
        batch_op.drop_index("idx_pm_project_updated_at")
        batch_op.drop_index("idx_pm_project_repo_url")
        batch_op.drop_index("idx_pm_project_name")
    op.drop_table("pm_projects")
