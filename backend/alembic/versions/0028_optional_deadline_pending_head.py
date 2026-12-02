"""Allow CEO/Founder/COO to omit deadlines on Task/Project creation so the Head sets it before releasing to employees.

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("tasks", "original_due_at", existing_type=sa.DateTime(), nullable=True)
    op.alter_column("tasks", "due_at", existing_type=sa.DateTime(), nullable=True)
    op.add_column("tasks", sa.Column("deadline_pending", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    op.add_column("projects", sa.Column("deadline_pending", sa.Boolean(), nullable=False, server_default=sa.text("0")))


def downgrade() -> None:
    op.drop_column("projects", "deadline_pending")
    op.drop_column("tasks", "deadline_pending")
    op.execute("UPDATE tasks SET due_at = created_at WHERE due_at IS NULL")
    op.execute("UPDATE tasks SET original_due_at = COALESCE(due_at, created_at) WHERE original_due_at IS NULL")
    op.alter_column("tasks", "due_at", existing_type=sa.DateTime(), nullable=False)
    op.alter_column("tasks", "original_due_at", existing_type=sa.DateTime(), nullable=False)
