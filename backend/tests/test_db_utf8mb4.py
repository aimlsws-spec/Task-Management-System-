"""Guarantee every table, text column, DB connection, and future DDL uses utf8mb4 / utf8mb4_unicode_ci."""

from datetime import date, timedelta

from sqlalchemy import Column, Integer, MetaData, String, Table, text
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

from app.core.db import MYSQL_CHARSET, MYSQL_COLLATION
from .helpers import ABC, API, make


def test_all_tables_and_columns_are_utf8mb4(seeded):
    with seeded() as s:
        schema_row = s.execute(
            text(
                "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME "
                "FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = DATABASE()"
            )
        ).one()
        assert schema_row[0] == MYSQL_CHARSET
        assert schema_row[1] == MYSQL_COLLATION

        bad_tables = s.execute(
            text(
                "SELECT TABLE_NAME, TABLE_COLLATION FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
                "AND (TABLE_COLLATION IS NULL OR TABLE_COLLATION != :coll)"
            ),
            {"coll": MYSQL_COLLATION},
        ).all()
        assert bad_tables == [], f"Tables not on {MYSQL_COLLATION}: {bad_tables}"

        bad_cols = s.execute(
            text(
                "SELECT TABLE_NAME, COLUMN_NAME, CHARACTER_SET_NAME, COLLATION_NAME "
                "FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND CHARACTER_SET_NAME IS NOT NULL "
                "AND (CHARACTER_SET_NAME != :cs OR COLLATION_NAME != :coll)"
            ),
            {"cs": MYSQL_CHARSET, "coll": MYSQL_COLLATION},
        ).all()
        assert bad_cols == [], f"Columns not on {MYSQL_CHARSET}/{MYSQL_COLLATION}: {bad_cols}"


def test_future_sqlalchemy_create_table_forces_utf8mb4():
    md = MetaData()
    tbl = Table(
        "future_feature_example",
        md,
        Column("id", Integer, primary_key=True),
        Column("label", String(100), nullable=False),
        mysql_charset="latin1",
        mysql_collate="latin1_swedish_ci",
    )
    ddl = str(CreateTable(tbl).compile(dialect=mysql.dialect()))
    assert "CHARSET=utf8mb4" in ddl
    assert "COLLATE utf8mb4_unicode_ci" in ddl
    assert "latin1" not in ddl


def test_four_byte_utf8mb4_emoji_round_trip(client, as_user, seeded):
    title = "Ship 🚀 Release Checklist 🔥✅"
    task = make(client, as_user, seeded, who="owner", assignee=ABC, title=title, due_date=str(date.today() + timedelta(days=2)))
    tid = task["id"]
    fetched = client.get(f"{API}/tasks/{tid}", headers=as_user("owner")).json()
    assert fetched["title"] == title
