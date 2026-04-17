"""add management daily summary table

Revision ID: a17c9d4e5f01
Revises: f2a8b7c1d9e3
Create Date: 2026-04-17 17:40:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a17c9d4e5f01"
down_revision = "f2a8b7c1d9e3"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("management_daily_summary"):
        op.create_table(
            "management_daily_summary",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("summary_date", sa.Date(), nullable=False),
            sa.Column("scope_type", sa.String(length=32), nullable=False, server_default="platform"),
            sa.Column("summary_markdown", sa.Text(), nullable=False),
            sa.Column("source_issue_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_issue_cursor_created_at", sa.DateTime(), nullable=True),
            sa.Column("last_issue_cursor_id", sa.Integer(), nullable=True),
            sa.Column("last_generated_at", sa.DateTime(), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="skipped"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("summary_date", "scope_type", name="uq_mds_date_scope"),
        )

    indexes = (
        {idx["name"] for idx in inspector.get_indexes("management_daily_summary")}
        if inspector.has_table("management_daily_summary")
        else set()
    )

    with op.batch_alter_table("management_daily_summary", schema=None) as batch_op:
        if "idx_mds_scope_date" not in indexes:
            batch_op.create_index("idx_mds_scope_date", ["scope_type", "summary_date"], unique=False)
        if "idx_mds_status" not in indexes:
            batch_op.create_index("idx_mds_status", ["status"], unique=False)


def downgrade():
    op.drop_table("management_daily_summary")
