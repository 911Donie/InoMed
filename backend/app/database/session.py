from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator
import uuid

from sqlalchemy import DateTime, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.orm.attributes import set_committed_value

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


_TZ_COLUMNS: dict = {}


def _restore_utc(target, *_args) -> None:
    """SQLite drops tzinfo from DateTime(timezone=True) columns. All values are stored in UTC,
    so re-attach UTC on load; otherwise the API emits offset-less ISO strings that browsers
    read as local time (e.g. a 10:00 IST follow-up shown as 04:30). No-op on PostgreSQL."""
    mapper = inspect(target).mapper
    keys = _TZ_COLUMNS.get(mapper)
    if keys is None:
        keys = [
            prop.key
            for prop in mapper.column_attrs
            if isinstance(prop.columns[0].type, DateTime) and prop.columns[0].type.timezone
        ]
        _TZ_COLUMNS[mapper] = keys
    state = target.__dict__
    for key in keys:
        value = state.get(key)
        if isinstance(value, datetime) and value.tzinfo is None:
            set_committed_value(target, key, value.replace(tzinfo=timezone.utc))


event.listen(Base, "load", _restore_utc, propagate=True)
event.listen(Base, "refresh", _restore_utc, propagate=True)


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def apply_rls_context(db: Session, user_id: uuid.UUID | None, role: str | None) -> None:
    """Propagates authenticated actor context to PostgreSQL Row-Level Security policies."""
    if engine.dialect.name == "postgresql":
        uid = str(user_id) if user_id else ""
        r = role or ""
        db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": uid})
        db.execute(text("SELECT set_config('app.current_user_role', :role, true)"), {"role": r})


@contextmanager
def db_transaction(db: Session):
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise

