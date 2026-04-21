"""add gitlab connector tables

Revision ID: b4f1b0e0b6e2
Revises: 2f5a14c8e2c1
Create Date: 2026-04-16 14:20:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b4f1b0e0b6e2"
down_revision = "2f5a14c8e2c1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cr_pull_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("repo_external_id", sa.String(length=64), nullable=False),
        sa.Column("pr_external_id", sa.String(length=64), nullable=False),
        sa.Column("pr_iid", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("web_url", sa.String(length=1000), nullable=False),
        sa.Column("author_username", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("connector_payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_type",
            "repo_external_id",
            "pr_external_id",
            name="uq_cr_pr_source_repo_pr",
        ),
    )
    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        batch_op.create_index("idx_cr_pr_status", ["status"], unique=False)
        batch_op.create_index("idx_cr_pr_updated_at", ["updated_at"], unique=False)

    op.create_table(
        "cr_review_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pr_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("result_markdown", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("reported_at", sa.DateTime(), nullable=True),
        sa.Column("report_fingerprint", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pr_id"], ["cr_pull_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_cr_task_idempotency_key"),
    )
    with op.batch_alter_table("cr_review_tasks", schema=None) as batch_op:
        batch_op.create_index("idx_cr_task_pr", ["pr_id"], unique=False)
        batch_op.create_index("idx_cr_task_status_created", ["status", "created_at"], unique=False)


def downgrade():
    op.drop_table("cr_review_tasks")

    op.drop_table("cr_pull_requests")
