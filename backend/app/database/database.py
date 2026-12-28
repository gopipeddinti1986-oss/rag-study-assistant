import os
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import DATABASE_URL, ENVIRONMENT


def build_engine(uri):
    url = make_url(uri)
    options = dict(pool_pre_ping=True, hide_parameters=True)
    if url.drivername == "sqlite":
        if url.database in (None, "", ":memory:"):
            options["poolclass"] = StaticPool
        else:
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        options["connect_args"] = {"check_same_thread": False}
    elif url.drivername in {"postgres", "postgresql", "postgresql+psycopg"}:
        url = url.set(drivername="postgresql+psycopg")
        if ENVIRONMENT == "production" and url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
            url = url.update_query_dict({"sslmode": "require"})
        options.update(
            pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
            max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "2")),
            pool_timeout=int(os.getenv("DB_POOL_TIMEOUT", "15")),
            pool_recycle=int(os.getenv("DB_POOL_RECYCLE", "300")),
            connect_args={"connect_timeout": 10, "prepare_threshold": None},
        )
    else:
        raise RuntimeError("Unsupported database driver")
    result = create_engine(url, **options)
    if url.drivername == "sqlite":
        @event.listens_for(result, "connect")
        def enable_constraints(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    return result


engine = build_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


def get_db():
    with SessionLocal() as db:
        yield db


@contextmanager
def transaction(db):
    """Commit once, including any transaction started by authentication."""
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
