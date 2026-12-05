"""Slow down password guessing and bulk sign-ups.

Each try is a row in the database, so the count holds however many server instances
are running and survives restarts. Rows older than a day are thrown away.
"""

import hashlib
import hmac
import os
from datetime import timedelta

from fastapi import Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Attempt, utcnow

MAX_FAILURES = 5
LOCK_WINDOW = timedelta(minutes=15)
SIGNUPS_PER_NETWORK = 5  # in an hour
SIGNUPS_PER_SITE = 100  # in a day, in case someone has many addresses
KEEP = timedelta(days=1)


def key(kind: str, value: str) -> str:
    """A keyed hash, so the table never holds an email or an address anyone could read back."""
    digest = hmac.new(get_settings().jwt_secret.encode(), value.encode(), hashlib.sha256).hexdigest()
    return f"{kind}:{digest}"


def client_address(request: Request) -> str:
    # Vercel writes x-forwarded-for itself. Anywhere else a visitor could make the header up.
    if os.environ.get("VERCEL"):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def take(db: Session, name: str, limit: int, window: timedelta) -> int:
    """Count one try. 0 if it may go ahead, otherwise the seconds until another one can."""
    now = utcnow()
    db.execute(delete(Attempt).where(Attempt.created_at < now - KEEP))
    db.commit()  # on its own: MySQL can deadlock a range delete against another visitor's insert
    attempt = Attempt(key=name, created_at=now)
    db.add(attempt)
    # Saved before counting, so tries made at the same moment cannot all slip under the limit.
    db.commit()
    recent = (Attempt.key == name, Attempt.created_at > now - window)
    if db.scalar(select(func.count(Attempt.id)).where(*recent)) <= limit:
        return 0
    db.delete(attempt)  # a refused try must not make the wait longer
    db.commit()
    oldest = db.scalar(select(func.min(Attempt.created_at)).where(*recent)) or now
    return int((oldest + window - now).total_seconds()) + 1


def clear(db: Session, name: str) -> None:
    db.execute(delete(Attempt).where(Attempt.key == name))
    db.commit()
