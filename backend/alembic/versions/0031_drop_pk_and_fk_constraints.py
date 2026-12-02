"""Remove all PRIMARY KEY and FOREIGN KEY constraints across MySQL tables while keeping AUTO_INCREMENT indexes intact.

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-02
"""

import sqlalchemy as sa

from alembic import op


revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def _safe_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _index_name(prefix: str, table: str, suffix: str) -> str:
    raw = f"{prefix}_{table}_{suffix}"
    return raw[:60]


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Drop every FOREIGN KEY constraint across all tables in the current database.
    fk_rows = conn.execute(
        sa.text(
            "SELECT TABLE_NAME, CONSTRAINT_NAME "
            "FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE CONSTRAINT_SCHEMA = DATABASE() AND CONSTRAINT_TYPE = 'FOREIGN KEY' "
            "ORDER BY TABLE_NAME, CONSTRAINT_NAME"
        )
    ).fetchall()

    for table_name, fk_name in fk_rows:
        conn.execute(sa.text(f"ALTER TABLE {_safe_ident(table_name)} DROP FOREIGN KEY {_safe_ident(fk_name)}"))

    # 2. Drop every PRIMARY KEY constraint, first adding a secondary INDEX on AUTO_INCREMENT / PK columns
    #    so MySQL InnoDB preserves AUTO_INCREMENT behavior and fast lookups.
    pk_tables = [
        r[0]
        for r in conn.execute(
            sa.text(
                "SELECT TABLE_NAME "
                "FROM information_schema.TABLE_CONSTRAINTS "
                "WHERE CONSTRAINT_SCHEMA = DATABASE() AND CONSTRAINT_TYPE = 'PRIMARY KEY' "
                "ORDER BY TABLE_NAME"
            )
        ).fetchall()
    ]

    for table_name in pk_tables:
        pk_cols = [
            r[0]
            for r in conn.execute(
                sa.text(
                    "SELECT COLUMN_NAME "
                    "FROM information_schema.KEY_COLUMN_USAGE "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :tbl AND CONSTRAINT_NAME = 'PRIMARY' "
                    "ORDER BY ORDINAL_POSITION"
                ),
                {"tbl": table_name},
            ).fetchall()
        ]
        auto_cols = [
            r[0]
            for r in conn.execute(
                sa.text(
                    "SELECT COLUMN_NAME "
                    "FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :tbl AND EXTRA LIKE '%auto_increment%'"
                ),
                {"tbl": table_name},
            ).fetchall()
        ]
        leading_non_pk_cols = {
            r[0]
            for r in conn.execute(
                sa.text(
                    "SELECT COLUMN_NAME "
                    "FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :tbl "
                    "AND INDEX_NAME != 'PRIMARY' AND SEQ_IN_INDEX = 1"
                ),
                {"tbl": table_name},
            ).fetchall()
        }
        existing_idx_names = {
            r[0]
            for r in conn.execute(
                sa.text(
                    "SELECT DISTINCT INDEX_NAME "
                    "FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :tbl"
                ),
                {"tbl": table_name},
            ).fetchall()
        }

        for acol in auto_cols:
            if acol not in leading_non_pk_cols:
                idx_name = _index_name("ix", table_name, acol)
                n = 1
                while idx_name in existing_idx_names:
                    idx_name = _index_name("ix", table_name, f"{acol}_{n}")
                    n += 1
                conn.execute(
                    sa.text(
                        f"CREATE INDEX {_safe_ident(idx_name)} ON {_safe_ident(table_name)} ({_safe_ident(acol)})"
                    )
                )
                existing_idx_names.add(idx_name)
                leading_non_pk_cols.add(acol)

        if pk_cols and not any(c in leading_non_pk_cols for c in pk_cols):
            idx_name = _index_name("ix", table_name, "key")
            n = 1
            while idx_name in existing_idx_names:
                idx_name = _index_name("ix", table_name, f"key_{n}")
                n += 1
            cols_sql = ", ".join(_safe_ident(c) for c in pk_cols)
            conn.execute(
                sa.text(f"CREATE INDEX {_safe_ident(idx_name)} ON {_safe_ident(table_name)} ({cols_sql})")
            )

        conn.execute(sa.text(f"ALTER TABLE {_safe_ident(table_name)} DROP PRIMARY KEY"))


def downgrade() -> None:
    # Dropping PK/FK constraints across all tables is forward-only.
    pass
