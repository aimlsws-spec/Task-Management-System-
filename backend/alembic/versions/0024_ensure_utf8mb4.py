"""Convert database schema, all existing tables, and all text columns to utf8mb4 (utf8mb4_unicode_ci).

Revision ID: 0024_ensure_utf8mb4
Revises: 0023_deadline_miss_tracking
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

TARGET_CHARSET = "utf8mb4"
TARGET_COLLATION = "utf8mb4_unicode_ci"


def upgrade() -> None:
    conn = op.get_bind()

    try:
        conn.execute(sa.text(f"ALTER DATABASE CHARACTER SET {TARGET_CHARSET} COLLATE {TARGET_COLLATION}"))
    except Exception:
        pass

    tables_to_convert = set(
        conn.execute(
            sa.text(
                "SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
                "AND (TABLE_COLLATION IS NULL OR TABLE_COLLATION != :coll)"
            ),
            {"coll": TARGET_COLLATION},
        ).scalars()
    )

    cols_to_convert = set(
        conn.execute(
            sa.text(
                "SELECT DISTINCT TABLE_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() "
                "AND CHARACTER_SET_NAME IS NOT NULL "
                "AND (CHARACTER_SET_NAME != :cs OR COLLATION_NAME != :coll)"
            ),
            {"cs": TARGET_CHARSET, "coll": TARGET_COLLATION},
        ).scalars()
    )

    all_targets = sorted(tables_to_convert | cols_to_convert)
    if not all_targets:
        return

    conn.execute(sa.text("SET FOREIGN_KEY_CHECKS = 0"))
    try:
        for table_name in all_targets:
            safe_name = table_name.replace("`", "``")
            conn.execute(
                sa.text(
                    f"ALTER TABLE `{safe_name}` "
                    f"CONVERT TO CHARACTER SET {TARGET_CHARSET} COLLATE {TARGET_COLLATION}"
                )
            )
    finally:
        conn.execute(sa.text("SET FOREIGN_KEY_CHECKS = 1"))


def downgrade() -> None:
    # Standardization to utf8mb4 is forward-only and non-destructive.
    pass
