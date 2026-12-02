"""Persist uploaded company logos in MySQL (no primary key or foreign keys).

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-02
"""

import mimetypes
import os
from datetime import datetime, timezone
from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from app.core.config import get_settings


revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def _logos_dir() -> Path:
    root = Path(get_settings().upload_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root
    return root / "logos"


def upgrade() -> None:
    op.create_table(
        "company_logos",
        sa.Column("filename", sa.String(120), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("data", sa.LargeBinary().with_variant(mysql.LONGBLOB, "mysql"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=False), nullable=False),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_company_logos_filename", "company_logos", ["filename"], unique=False)

    # Best-effort backfill of any local disk logo files already referenced by companies.logo_url.
    bind = op.get_bind()
    logos_dir = _logos_dir()
    if logos_dir.is_dir():
        rows = bind.execute(sa.text("SELECT logo_url FROM companies WHERE logo_url IS NOT NULL")).fetchall()
        tbl = sa.table(
            "company_logos",
            sa.column("filename", sa.String(120)),
            sa.column("content_type", sa.String(100)),
            sa.column("data", sa.LargeBinary()),
            sa.column("created_at", sa.DateTime()),
        )
        seen: set[str] = set()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for (logo_url,) in rows:
            if not logo_url or not str(logo_url).startswith("/api/v1/companies/logos/"):
                continue
            fn = os.path.basename(str(logo_url))
            if not fn or fn in seen:
                continue
            seen.add(fn)
            disk_path = logos_dir / fn
            if disk_path.is_file():
                mime, _ = mimetypes.guess_type(fn)
                bind.execute(
                    tbl.insert().values(
                        filename=fn,
                        content_type=mime or "application/octet-stream",
                        data=disk_path.read_bytes(),
                        created_at=now,
                    )
                )


def downgrade() -> None:
    op.drop_index("ix_company_logos_filename", table_name="company_logos")
    op.drop_table("company_logos")
