"""SQLAlchemy engine and request sessions. Pooling depends on SQLite, MySQL or serverless Postgres."""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from .config import get_settings


class Base(DeclarativeBase):
    """Declarative base for every table in models.py."""


def make_engine(url: str):
    """Build an engine for this database URL, with pooling that fits the host."""
    # hide_parameters: keep values such as customers' phone numbers out of database error messages.
    kwargs = {"pool_pre_ping": True, "hide_parameters": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    elif os.environ.get("VERCEL"):
        # Serverless: each function instance is short-lived, so let the database's own pooler hold connections.
        kwargs["poolclass"] = NullPool
    return create_engine(url, **kwargs)


engine = make_engine(get_settings().sqlalchemy_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Yield a session for one request and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
