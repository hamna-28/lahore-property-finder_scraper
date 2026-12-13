import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Connection, CursorResult, Engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = Path(
    os.environ.get(
        "LAHORE_FINDER_DATABASE",
        str(PROJECT_DIR / "data" / "lahore_property_finder.sqlite3"),
    )
).expanduser()


class Base(DeclarativeBase):
    pass


def _create_engine(database_path: Path) -> Engine:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    database_engine = create_engine(
        URL.create("sqlite", database=str(database_path)),
        connect_args={"check_same_thread": False, "timeout": 30},
        poolclass=NullPool,
    )

    @event.listens_for(database_engine, "connect")
    def set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        del _connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA busy_timeout = 30000")
        cursor.close()

    return database_engine


engine = _create_engine(DATABASE_PATH)
_engine_path = DATABASE_PATH
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _configure_engine_for_current_path() -> None:
    global engine, _engine_path
    if DATABASE_PATH == _engine_path:
        return
    engine.dispose()
    engine = _create_engine(DATABASE_PATH)
    _engine_path = DATABASE_PATH
    SessionLocal.configure(bind=engine)


def get_db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    _configure_engine_for_current_path()

    from app.models import PLAN_CATALOG, Plan

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode = WAL")
    Base.metadata.create_all(bind=engine)

    with SessionLocal.begin() as session:
        for plan_data in PLAN_CATALOG:
            if session.get(Plan, plan_data["id"]) is None:
                session.add(Plan(**plan_data))


def initialize_database() -> None:
    """Compatibility alias for older startup and test callers."""
    init_db()


class _LegacyConnection:
    """Adapt the old test helper's execute signature to SQLAlchemy Core."""

    def __init__(self, connection: Connection):
        self._connection = connection

    def execute(self, statement: str, parameters=()) -> CursorResult:
        return self._connection.exec_driver_sql(statement, parameters)


@contextmanager
def transaction():
    """Compatibility context manager; application database work uses ORM sessions."""
    _configure_engine_for_current_path()
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        yield _LegacyConnection(connection)
