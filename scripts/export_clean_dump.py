"""Build a clean, priority-data-only, PK/FK-free MySQL dump at Alembic head (rev 0031).

Uses TMS_TEST_DATABASE_URL (the dedicated *_test database) so the developer's main
local database is never modified or wiped.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, inspect, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.models_registry  # noqa: E402,F401
from app.core.config import get_settings  # noqa: E402
from app.seed import seed_core  # noqa: E402

PRIORITY_TABLES = {
    "alembic_version",
    "roles",
    "permissions",
    "role_permissions",
    "departments",
    "notification_rules",
    "reminder_rules",
    "work_calendar_rules",
    "system_settings",
    "task_categories",
    "task_types",
}


def _find_mysqldump() -> tuple[str, str]:
    mysqldump = shutil.which("mysqldump") or r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe"
    mysql_cli = shutil.which("mysql") or r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
    if not Path(mysqldump).is_file():
        raise RuntimeError(f"mysqldump not found at {mysqldump}")
    if not Path(mysql_cli).is_file():
        raise RuntimeError(f"mysql client not found at {mysql_cli}")
    return mysqldump, mysql_cli


def _drop_all_tables(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for tbl in conn.execute(
            text(
                "SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'"
            )
        ).scalars():
            conn.execute(text(f"DROP TABLE IF EXISTS `{tbl.replace('`', '``')}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


def main() -> None:
    mysqldump, mysql_cli = _find_mysqldump()
    test_url = os.environ.get("TMS_TEST_DATABASE_URL") or dotenv_values(BACKEND / ".env").get("TMS_TEST_DATABASE_URL")
    if not test_url:
        raise RuntimeError("Set TMS_TEST_DATABASE_URL in backend/.env")

    parsed = urlparse(test_url)
    db_name = parsed.path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(f"Refusing to wipe non-test database: {db_name}")

    user = unquote(parsed.username or "root")
    password = unquote(parsed.password or "")
    host = parsed.hostname or "localhost"
    port = str(parsed.port or 3306)

    os.environ["TMS_DATABASE_URL"] = test_url
    get_settings.cache_clear()

    eng = create_engine(test_url)
    try:
        # 1. Clean slate on *_test DB, run Alembic 0001 -> 0031, and seed ONLY core priority tables
        _drop_all_tables(eng)
        cfg = Config(str(BACKEND / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND / "alembic"))
        cfg.set_main_option("sqlalchemy.url", test_url)
        command.upgrade(cfg, "head")

        with sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)() as db:
            seed_core(db)
            # Clear the 0015 legacy default company row so Founders create their own company cleanly on signup
            db.execute(text("DELETE FROM companies"))
            db.execute(text("ALTER TABLE companies AUTO_INCREMENT = 1"))
            db.commit()

        # 2. Verify 0 PKs, 0 FKs, 0 non-priority rows
        with eng.connect() as conn:
            insp = inspect(conn)
            tables = insp.get_table_names()
            for tbl in tables:
                pks = insp.get_pk_constraint(tbl).get("constrained_columns") or []
                fks = insp.get_foreign_keys(tbl)
                assert pks == [], f"Unexpected PK on {tbl}: {pks}"
                assert fks == [], f"Unexpected FK on {tbl}: {fks}"
                cnt = conn.execute(text(f"SELECT COUNT(*) FROM `{tbl}`")).scalar() or 0
                if tbl in PRIORITY_TABLES:
                    assert cnt > 0, f"Priority table {tbl} is unexpectedly empty!"
                    print(f"  [PRIORITY] {tbl}: {cnt} rows")
                else:
                    assert cnt == 0, f"Non-priority table {tbl} has {cnt} rows!"
            depts = conn.execute(text("SELECT code, is_system FROM departments")).fetchall()
            print("  [DEPARTMENTS]", depts)
            assert {d[0] for d in depts} == {"MGMT", "UNASSIGNED"}

            non_nullable = conn.execute(
                text(
                    "SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME != 'alembic_version' "
                    "AND IS_NULLABLE = 'NO' "
                    "AND EXTRA NOT LIKE '%auto_increment%' "
                    "AND EXTRA NOT LIKE '%GENERATED%'"
                )
            ).fetchall()
            assert non_nullable == [], f"Unexpected NOT NULL columns: {non_nullable}"
            print("  [NULLABLE] All non-auto_increment, non-generated app columns are NULLABLE.")

        # 3. Export via mysqldump with cPanel-safe flags
        env = os.environ.copy()
        if password:
            env["MYSQL_PWD"] = password

        dump_cmd = [
            mysqldump,
            f"-h{host}",
            f"-P{port}",
            f"-u{user}",
            "--single-transaction",
            "--no-tablespaces",
            "--skip-triggers",
            "--set-gtid-purged=OFF",
            "--default-character-set=utf8mb4",
            db_name,
        ]
        res = subprocess.run(dump_cmd, env=env, capture_output=True, text=True, encoding="utf-8", check=True)
        sql_out = res.stdout

        assert "PRIMARY KEY" not in sql_out, "Dump unexpectedly contains PRIMARY KEY!"
        assert "FOREIGN KEY" not in sql_out, "Dump unexpectedly contains FOREIGN KEY!"

        root_dump = ROOT / "tms_db_dump.sql"
        backend_dump = BACKEND / "tms_db_dump.sql"
        root_dump.write_text(sql_out, encoding="utf-8")
        backend_dump.write_text(sql_out, encoding="utf-8")
        print(f"\nExported clean dump ({len(sql_out):,} chars) -> {root_dump} & {backend_dump}")

        # 4. Verify round-trip SQL import into empty *_test DB
        _drop_all_tables(eng)
        imp_cmd = [
            mysql_cli,
            f"-h{host}",
            f"-P{port}",
            f"-u{user}",
            "--default-character-set=utf8mb4",
            db_name,
        ]
        subprocess.run(imp_cmd, input=sql_out, env=env, capture_output=True, text=True, encoding="utf-8", check=True)

        with eng.connect() as conn:
            ver_tables = inspect(conn).get_table_names()
            assert len(ver_tables) == len(tables)
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            print(f"Verified clean SQL import into empty DB: {len(ver_tables)} tables, alembic_version={rev}")
    finally:
        eng.dispose()


if __name__ == "__main__":
    main()
