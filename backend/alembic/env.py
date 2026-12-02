from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool, text

import app.models_registry  # noqa: F401  (register all models)
from alembic import context
from app.core.config import get_settings
from app.core.db import Base, MYSQL_CHARSET, MYSQL_COLLATION

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
target_metadata = Base.metadata


def _ensure_connection_utf8mb4(connection) -> None:
    """Keep database schema defaults and session collation on utf8mb4 for all new migrations and raw DDL."""
    try:
        connection.execute(text(f"ALTER DATABASE CHARACTER SET {MYSQL_CHARSET} COLLATE {MYSQL_COLLATION}"))
    except Exception:
        # Hosting users without schema-level ALTER privilege still enforce utf8mb4 via CreateTable compiler + table DDL.
        pass
    connection.execute(text(f"SET NAMES {MYSQL_CHARSET} COLLATE {MYSQL_COLLATION}"))


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_name="mysql",
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with connectable.begin() as init_conn:
        _ensure_connection_utf8mb4(init_conn)
    with connectable.connect() as connection:
        connection.execute(text(f"SET NAMES {MYSQL_CHARSET} COLLATE {MYSQL_COLLATION}"))
        connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
