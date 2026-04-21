"""add project target branches and file exclude patterns

Revision ID: d4e5f6a7b8c9
Revises: c1b2d3e4f5a6
Create Date: 2026-04-17 14:25:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d4e5f6a7b8c9"
down_revision = "c1b2d3e4f5a6"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("pm_projects")}

    with op.batch_alter_table("pm_projects", schema=None) as batch_op:
        if "target_branches" not in columns:
            batch_op.add_column(
                sa.Column("target_branches", sa.String(length=1000), nullable=False, server_default="")
            )
        if "file_exclude_patterns" not in columns:
            batch_op.add_column(
                sa.Column("file_exclude_patterns", sa.Text(), nullable=True)
            )
    op.execute("UPDATE pm_projects SET file_exclude_patterns = '' WHERE file_exclude_patterns IS NULL")
    with op.batch_alter_table("pm_projects", schema=None) as batch_op:
        batch_op.alter_column("file_exclude_patterns", existing_type=sa.Text(), nullable=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("pm_projects")}
    with op.batch_alter_table("pm_projects", schema=None) as batch_op:
        if "file_exclude_patterns" in columns:
            batch_op.drop_column("file_exclude_patterns")
        if "target_branches" in columns:
            batch_op.drop_column("target_branches")
