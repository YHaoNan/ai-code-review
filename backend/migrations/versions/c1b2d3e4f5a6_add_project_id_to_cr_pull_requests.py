"""add project_id to cr_pull_requests

Revision ID: c1b2d3e4f5a6
Revises: f2a8b7c1d9e3
Create Date: 2026-04-17 11:55:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c1b2d3e4f5a6"
down_revision = "f2a8b7c1d9e3"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    columns = {c["name"] for c in inspector.get_columns("cr_pull_requests")}
    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        if "project_id" not in columns:
            batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))

    indexes = {i["name"] for i in inspector.get_indexes("cr_pull_requests")}
    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        if "idx_cr_pr_project" not in indexes:
            batch_op.create_index("idx_cr_pr_project", ["project_id"], unique=False)


def downgrade():
    with op.batch_alter_table("cr_pull_requests", schema=None) as batch_op:
        batch_op.drop_index("idx_cr_pr_project")
        batch_op.drop_column("project_id")
