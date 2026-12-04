from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import get_settings
from app.db.models import Base


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    engine = create_engine(
        url, connect_args={"check_same_thread": False} if "sqlite" in url else {}
    )
    if "sqlite" in url:

        @event.listens_for(engine, "connect")
        def _pragmas(dbapi_conn, _):  # durability + FK enforcement
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    Base.metadata.create_all(engine)
    _add_missing_columns(engine)
    return engine


def _add_missing_columns(engine: Engine) -> None:
    """create_all never alters a table that exists, so an older database gets new columns here."""
    cols = {c["name"] for c in inspect(engine).get_columns("sessions")}
    wanted = {
        "student_id": "VARCHAR(36)",
        "photo_sha": "VARCHAR(64)",
        "boxes": "JSON",
        "doubt_id": "VARCHAR(36)",
    }
    with engine.begin() as conn:
        for name, kind in wanted.items():
            if name not in cols:
                conn.execute(text(f"ALTER TABLE sessions ADD COLUMN {name} {kind}"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_sessions_student_id ON sessions (student_id)"))


def get_db() -> Iterator[Session]:
    with sessionmaker(get_engine(), expire_on_commit=False)() as db:
        yield db
