from contextlib import contextmanager
from typing import Generator
import uuid

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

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

