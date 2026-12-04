"""Add nullable supervised_department_ids JSON column to role_invites so CEO can assign departments under COO at invite time.

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-03
"""

import sqlalchemy as sa

from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    exists = conn.execute(
        sa.text(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'role_invites' AND COLUMN_NAME = 'supervised_department_ids'"
        )
    ).scalar()
    if not exists:
        op.add_column("role_invites", sa.Column("supervised_department_ids", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("role_invites", "supervised_department_ids")
