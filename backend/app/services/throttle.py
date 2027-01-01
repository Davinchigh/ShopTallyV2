"""Slow down password guessing and bulk sign-ups.

Each try is a row in the database, so the count holds however many server instances
are running and survives restarts. Rows older than a day are thrown away.
"""

import hashlib
import hmac
import os
from datetime import timedelta

from fastapi import Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Attempt, utcnow
from ..repositories import attempts as attempt_rows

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
    """The visitor's address. On Vercel the platform writes x-forwarded-for; elsewhere that header can be made up."""
    if os.environ.get("VERCEL"):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def take(db: Session, name: str, limit: int, window: timedelta) -> int:
    """Count one try. 0 if it may go ahead, otherwise the seconds until another one can."""
    now = utcnow()
    attempt_rows.delete_older_than(db, now - KEEP)
    db.commit()  # on its own: MySQL can deadlock a range delete against another visitor's insert
    attempt = Attempt(key=name, created_at=now)
    attempt_rows.add(db, attempt)
    # Saved before counting, so tries made at the same moment cannot all slip under the limit.
    db.commit()
    since = now - window
    if attempt_rows.count_since(db, name, since) <= limit:
        return 0
    attempt_rows.delete_one(db, attempt)  # a refused try must not make the wait longer
    db.commit()
    oldest = attempt_rows.oldest_since(db, name, since) or now
    return int((oldest + window - now).total_seconds()) + 1


def clear(db: Session, name: str) -> None:
    """Forget counted tries for this key after a successful login."""
    attempt_rows.delete_key(db, name)
    db.commit()
