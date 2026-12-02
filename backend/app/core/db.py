from collections.abc import Iterator

from fastapi import Depends
from sqlalchemy import BigInteger, create_engine, event
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import Engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.schema import CreateTable

from app.core.config import get_settings

MYSQL_CHARSET = "utf8mb4"
MYSQL_COLLATION = "utf8mb4_unicode_ci"


@compiles(CreateTable, "mysql")
def _compile_mysql_create_table_utf8mb4(element: CreateTable, compiler, **kw) -> str:
    """Guarantee every future SQLAlchemy / Alembic table is created with InnoDB + utf8mb4 + utf8mb4_unicode_ci."""
    opts = element.element.dialect_options["mysql"]
    opts["charset"] = MYSQL_CHARSET
    opts["collate"] = MYSQL_COLLATION
    opts.setdefault("engine", "InnoDB")
    return compiler.visit_create_table(element, **kw)


class Base(DeclarativeBase):
    pass


PK = BigInteger  # BIGINT everywhere (primary and foreign keys must share one type in MySQL)
# Naive UTC timestamps with microsecond precision.
UTCDateTime = mysql.DATETIME(fsp=6)


def make_engine(url: str) -> Engine:
    """MySQL 8 is the only supported database (project decision). No other engine is accepted."""
    if not url.startswith("mysql+pymysql://"):
        raise RuntimeError("Only MySQL is supported: TMS_DATABASE_URL must start with 'mysql+pymysql://'")
    eng = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"charset": MYSQL_CHARSET},
    )

    @event.listens_for(eng, "connect")
    def _set_utf8mb4_session(dbapi_connection, _connection_record) -> None:
        with dbapi_connection.cursor() as cur:
            cur.execute(f"SET NAMES {MYSQL_CHARSET} COLLATE {MYSQL_COLLATION}")

    return eng


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One session per request. Commit on success, roll back on error.

    ALWAYS inject it via `DB` (below), never `Depends(get_db)`: with the default scope FastAPI runs the code
    after `yield` AFTER the response has been sent, so the client could read stale data, and a failed commit
    would surface after a 200 had already gone out. scope="function" runs the commit right after the endpoint
    returns and BEFORE the response is sent."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Use as:  db: Session = DB
DB = Depends(get_db, scope="function")
