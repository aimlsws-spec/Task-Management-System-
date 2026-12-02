"""Make all non-auto-increment, non-generated application columns nullable so the deployer can freely clear or edit rows.

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-02
"""

import sqlalchemy as sa

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def _safe_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _sql_literal(val: str) -> str:
    return "'" + val.replace("\\", "\\\\").replace("'", "''") + "'"


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT, EXTRA, "
            "CHARACTER_SET_NAME, COLLATION_NAME "
            "FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME != 'alembic_version' "
            "AND IS_NULLABLE = 'NO' "
            "AND EXTRA NOT LIKE '%auto_increment%' "
            "AND EXTRA NOT LIKE '%GENERATED%' "
            "ORDER BY TABLE_NAME, ORDINAL_POSITION"
        )
    ).fetchall()

    for tbl, col, col_type, col_default, _extra, charset, collation in rows:
        parts = [_safe_ident(col), col_type]
        if charset and collation:
            parts.append(f"CHARACTER SET {charset} COLLATE {collation}")
        parts.append("NULL")
        if col_default is not None:
            parts.append(f"DEFAULT {_sql_literal(str(col_default))}")
        else:
            parts.append("DEFAULT NULL")
        stmt = f"ALTER TABLE {_safe_ident(tbl)} MODIFY COLUMN {' '.join(parts)}"
        conn.execute(sa.text(stmt))


def downgrade() -> None:
    # Relaxing NOT NULL constraints is forward-only and non-destructive.
    pass
