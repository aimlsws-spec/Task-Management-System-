"""Add post_name to role_invites

Revision ID: 0021
Revises: 0020
Create Date: 2026-11-30 14:35:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0021'
down_revision = '0020'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c['name'] for c in insp.get_columns('role_invites')]
    if 'post_name' not in cols:
        conn.execute(sa.text("""
            ALTER TABLE role_invites
            ADD COLUMN post_name VARCHAR(100) NULL AFTER role_id;
        """))


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c['name'] for c in insp.get_columns('role_invites')]
    if 'post_name' in cols:
        conn.execute(sa.text("""
            ALTER TABLE role_invites
            DROP COLUMN post_name;
        """))
