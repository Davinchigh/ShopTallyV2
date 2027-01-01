"""Counted login and sign-up tries. Keys are hashes, never a raw email or address."""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..models import Attempt


def delete_older_than(db: Session, cutoff: datetime) -> None:
    """Throw away tries older than a day so the table stays small."""
    db.execute(delete(Attempt).where(Attempt.created_at < cutoff))


def add(db: Session, attempt: Attempt) -> Attempt:
    """Record one try. Saved before counting, so simultaneous tries cannot all slip under the limit."""
    db.add(attempt)
    return attempt


def count_since(db: Session, key: str, since: datetime) -> int:
    """How many tries with this key happened after `since`."""
    return db.scalar(select(func.count(Attempt.id)).where(Attempt.key == key, Attempt.created_at > since)) or 0


def oldest_since(db: Session, key: str, since: datetime) -> datetime | None:
    """The oldest try still inside the window, used to say when another try may go ahead."""
    return db.scalar(select(func.min(Attempt.created_at)).where(Attempt.key == key, Attempt.created_at > since))


def delete_one(db: Session, attempt: Attempt) -> None:
    """Remove a refused try so it does not make the wait longer."""
    db.delete(attempt)


def delete_key(db: Session, key: str) -> None:
    """Clear the count after a successful login. Only wrong passwords stay counted."""
    db.execute(delete(Attempt).where(Attempt.key == key))
