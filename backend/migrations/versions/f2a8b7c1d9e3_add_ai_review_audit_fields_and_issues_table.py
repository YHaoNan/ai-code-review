"""add ai review audit fields and issues table

Revision ID: f2a8b7c1d9e3
Revises: e8c1a4f9d2b7
Create Date: 2026-04-16 19:10:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "f2a8b7c1d9e3"
down_revision = "e8c1a4f9d2b7"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    pr_columns = {c["name"] for c in inspector.get_columns("cr_pull_requests")}
    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        if "head_branch" not in pr_columns:
            batch_op.add_column(sa.Column("head_branch", sa.String(length=255), nullable=False, server_default=""))
        if "base_branch" not in pr_columns:
            batch_op.add_column(sa.Column("base_branch", sa.String(length=255), nullable=False, server_default=""))
        if "head_sha" not in pr_columns:
            batch_op.add_column(sa.Column("head_sha", sa.String(length=128), nullable=True))
        if "base_sha" not in pr_columns:
            batch_op.add_column(sa.Column("base_sha", sa.String(length=128), nullable=True))

    task_columns = {c["name"] for c in inspector.get_columns("cr_review_tasks")}
    with op.batch_alter_table("cr_review_tasks", schema=None) as batch_op:
        if "summary_markdown" not in task_columns:
            batch_op.add_column(sa.Column("summary_markdown", sa.Text(), nullable=True))
        if "dropped_stats_json" not in task_columns:
            batch_op.add_column(sa.Column("dropped_stats_json", sa.JSON(), nullable=True))
        if "dropped_reasons_json" not in task_columns:
            batch_op.add_column(sa.Column("dropped_reasons_json", sa.JSON(), nullable=True))
        if "external_comment_id" not in task_columns:
            batch_op.add_column(sa.Column("external_comment_id", sa.String(length=255), nullable=True))

    task_columns_after_add = {c["name"] for c in inspector.get_columns("cr_review_tasks")}
    if "dropped_stats_json" in task_columns_after_add:
        op.execute(sa.text("UPDATE cr_review_tasks SET dropped_stats_json = JSON_OBJECT() WHERE dropped_stats_json IS NULL"))
    if "dropped_reasons_json" in task_columns_after_add:
        op.execute(sa.text("UPDATE cr_review_tasks SET dropped_reasons_json = JSON_OBJECT() WHERE dropped_reasons_json IS NULL"))
    with op.batch_alter_table("cr_review_tasks", schema=None) as batch_op:
        if "dropped_stats_json" in task_columns_after_add:
            batch_op.alter_column("dropped_stats_json", existing_type=sa.JSON(), nullable=False)
        if "dropped_reasons_json" in task_columns_after_add:
            batch_op.alter_column("dropped_reasons_json", existing_type=sa.JSON(), nullable=False)

    if not inspector.has_table("cr_review_issues"):
        op.create_table(
            "cr_review_issues",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("task_id", sa.Integer(), nullable=False),
            sa.Column("pr_id", sa.Integer(), nullable=False),
            sa.Column("filename", sa.String(length=1000), nullable=False),
            sa.Column("start_line", sa.Integer(), nullable=True),
            sa.Column("end_line", sa.Integer(), nullable=True),
            sa.Column("category_id", sa.Integer(), nullable=False),
            sa.Column("severity_id", sa.Integer(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("suggestion", sa.Text(), nullable=False),
            sa.Column("source_slice_index", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    issue_indexes = {i["name"] for i in inspector.get_indexes("cr_review_issues")} if inspector.has_table("cr_review_issues") else set()
    with op.batch_alter_table("cr_review_issues", schema=None) as batch_op:
        if "idx_cr_issue_task" not in issue_indexes:
            batch_op.create_index("idx_cr_issue_task", ["task_id"], unique=False)
        if "idx_cr_issue_pr" not in issue_indexes:
            batch_op.create_index("idx_cr_issue_pr", ["pr_id"], unique=False)
    if "idx_cr_issue_filename" not in issue_indexes:
        # mysql utf8mb4 + varchar(1000) full index may exceed max key length
        op.execute(sa.text("CREATE INDEX idx_cr_issue_filename ON cr_review_issues (filename(191))"))


def downgrade():
    op.drop_table("cr_review_issues")

    with op.batch_alter_table("cr_review_tasks", schema=None) as batch_op:
        batch_op.drop_column("external_comment_id")
        batch_op.drop_column("dropped_reasons_json")
        batch_op.drop_column("dropped_stats_json")
        batch_op.drop_column("summary_markdown")

    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        batch_op.drop_column("base_sha")
        batch_op.drop_column("head_sha")
        batch_op.drop_column("base_branch")
        batch_op.drop_column("head_branch")
